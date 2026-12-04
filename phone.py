# Passive phone line monitor for the T65.
#
# Decodes haak, bel and kiespulsen from the two PC817 optocoupler sensors.
# Never drives the line, it only watches.
#
#   S1 (GPIO5): low = lijnspanning hoog (op de haak), high = opgenomen
#   S2 (GPIO6): low while current flows a -> b through its LED (AC coupled)
#
# Timings measured on 2026-12-04 with a Cisco SPA112 + Dialor2 converter:
#   - bellen: 25 Hz, S2 low ~18 ms every 40 ms, cadence 2 s on / 4 s off.
#     S2 bounces ~0.3 ms on each falling edge. S1 glitches high for
#     2-3.4 ms twice per cycle.
#   - opnemen / opleggen: one clean S1 edge. Opnemen also gives one S2
#     pulse of ~4.7 ms, starting at the same moment. Opnemen during a ring
#     burst gives a few more S2 pulses of ~10.8 ms, up to ~100 ms later.
#   - kiezen: NOT visible on S1 (the converter keeps the voltage below the
#     threshold). Every kiespuls gives one S2 pulse of 4.3-5.1 ms, ~107 ms
#     apart. Winding up the kiesschijf gives one S2 pulse of 1.0-2.6 ms,
#     0.35-0.55 s before the first kiespuls.
#   - the other side hanging up: one S2 pulse of 2.7-3.15 ms (SPA112).
#     That overlaps with winding up, so the difference is made by what
#     follows: a kiespuls within a second, or nothing.
#   - unexplained S2 spikes of ~0.5 ms now and then (ATA or converter).
#
# Events returned by Phone.poll(), as (name, arg) tuples:
#   ('offhook', answered)  hoorn opgenomen; answered=True if it was bellen
#   ('onhook', None)       hoorn opgelegd
#   ('ringing', None)      first ring burst of an incoming call
#   ('ring_on', None)      start of each ring burst
#   ('ring_off', None)     end of each ring burst
#   ('ring_stop', None)    caller gave up (no ring for RING_STOP_US)
#   ('remote_hangup', None) the other side hung up (seen with the SPA112),
#                          reported SHORT_ALONE_US after it happened
#   ('pulse', n)           n-th kiespuls of the current digit
#   ('digit', d)           digit complete, 0-9 (10 pulses = 0)
#   ('number', s)          all digits dialed since opnemen or since the last
#                          'number', once no digit followed for NUMBER_END_US
#                          (or at opleggen)

import array, machine, micropython, time

micropython.alloc_emergency_exception_buf(100)

# All times in microseconds
S1_OFFHOOK_US = 15000       # S1 high this long = opgenomen (ring glitches are < 4 ms)
S1_ONHOOK_US = 300000       # S1 low this long = opgelegd
NOISE_US = 800              # S2 pulses shorter than this are ignored
PULSE_US = 3800             # opgenomen: longer = kiespuls, shorter = wind-up or remote hangup
PULSE_MAX_US = 8000         # opgenomen: longer = tail of the ring current, ignored
SHORT_ALONE_US = 1000000    # short pulse without a kiespuls this soon after = remote hangup
RING_US = 3000              # op de haak: S2 pulses longer than this are ring pulses
BLANK_US = 250000           # ignore S2 pulses starting this soon after opnemen
DIGIT_END_US = 300000       # no kiespuls for this long = digit complete
NUMBER_END_US = 4000000     # no new digit for this long = number complete
RING_PAIR_US = 100000       # two ring pulses within this = ring burst
RING_BURST_END_US = 150000  # no ring pulse for this long = burst over
RING_STOP_US = 6000000      # no ring pulse for this long = call gone

# Event ring buffer, filled from hard IRQs (no allocation allowed there).
# Each entry: timestamp in _t, and in _v bit 1 = sensor (0 = S1, 1 = S2),
# bit 0 = pin level.
_N = 1024
_MASK = _N - 1
_t = array.array('i', [0] * _N)
_v = bytearray(_N)
_head = 0
_tail = 0
dropped = 0

def _irq_s1(pin):
  global _head, dropped
  i = _head
  n = (i + 1) & _MASK
  if n == _tail:
    dropped += 1
    return
  _t[i] = time.ticks_us()
  _v[i] = pin.value()
  _head = n

def _irq_s2(pin):
  global _head, dropped
  i = _head
  n = (i + 1) & _MASK
  if n == _tail:
    dropped += 1
    return
  _t[i] = time.ticks_us()
  _v[i] = 2 | pin.value()
  _head = n


class Phone:
  def __init__(self, s1_pin=5, s2_pin=6, debug=False):
    self.debug = debug              # also emit ('s2', width_us) for every S2 pulse
    self.s1 = machine.Pin(s1_pin, machine.Pin.IN, machine.Pin.PULL_UP)
    self.s2 = machine.Pin(s2_pin, machine.Pin.IN, machine.Pin.PULL_UP)
    now = time.ticks_us()

    self.s1_raw = self.s1.value()   # last seen S1 level
    self.s1_edge = now              # time of last S1 edge
    self.hook = self.s1_raw         # debounced: 1 = opgenomen, 0 = op de haak
    self.blanking = False

    self.s2_low = False
    self.s2_fall = now

    self.pulses = 0
    self.last_pulse = now
    self.number = ''                # digits dialed so far
    self.last_digit = now
    self.short = False              # short S2 pulse seen, waiting to see if a kiespuls follows
    self.short_at = now

    self.ring_cand = False          # a ring pulse was seen < RING_PAIR_US ago
    self.burst = False
    self.ringing = False
    self.last_ring = now

    self.events = []

    both = machine.Pin.IRQ_RISING | machine.Pin.IRQ_FALLING
    self.s1.irq(_irq_s1, both, hard=True)
    self.s2.irq(_irq_s2, both, hard=True)

  def poll(self):
    """Process buffered edges and timeouts. Call often (every ~10 ms).
    Returns a list of (name, arg) events."""
    global _tail
    while _tail != _head:
      t = _t[_tail]
      v = _v[_tail]
      _tail = (_tail + 1) & _MASK
      self._advance(t)
      if v & 2:
        self._s2(t, v & 1)
      else:
        self.s1_raw = v & 1
        self.s1_edge = t
    self._advance(time.ticks_us())
    ev = self.events
    self.events = []
    return ev

  def _emit(self, name, arg=None):
    self.events.append((name, arg))

  # Apply all timeouts up to time t. Runs on every poll, so none of the
  # stored timestamps gets old enough for ticks_diff to wrap.
  def _advance(self, t):
    if self.s1_raw != self.hook:
      d = time.ticks_diff(t, self.s1_edge)
      if self.s1_raw and d >= S1_OFFHOOK_US:
        self.hook = 1
        self.blanking = True
        answered = self.ringing
        self.ringing = self.burst = self.ring_cand = False
        self.pulses = 0
        self.short = False
        self.number = ''
        self._emit('offhook', answered)
      elif not self.s1_raw and d >= S1_ONHOOK_US:
        self.hook = 0
        self.pulses = 0      # opgelegd halfway through a digit: drop it
        self.short = False
        if self.number:
          self._emit('number', self.number)
          self.number = ''
        self._emit('onhook')

    if self.pulses and time.ticks_diff(t, self.last_pulse) >= DIGIT_END_US:
      d = self.pulses % 10
      self.pulses = 0
      self.number += str(d)
      self.last_digit = t
      self._emit('digit', d)

    if self.number and not self.pulses and time.ticks_diff(t, self.last_digit) >= NUMBER_END_US:
      self._emit('number', self.number)
      self.number = ''

    if self.short and time.ticks_diff(t, self.short_at) >= SHORT_ALONE_US:
      self.short = False
      self._emit('remote_hangup')

    d = time.ticks_diff(t, self.last_ring)
    if self.ring_cand and d >= RING_PAIR_US:
      self.ring_cand = False
    if self.burst and d >= RING_BURST_END_US:
      self.burst = False
      self._emit('ring_off')
    if self.ringing and d >= RING_STOP_US:
      self.ringing = False
      self._emit('ring_stop')

  def _s2(self, t, level):
    if level == 0:
      self.s2_low = True
      self.s2_fall = t
      return
    if not self.s2_low:
      return
    self.s2_low = False
    w = time.ticks_diff(t, self.s2_fall)
    if self.debug:
      self._emit('s2', w)
    if w < NOISE_US:
      return

    if self.hook:
      # opgenomen: S2 can only be kiezen
      if self.blanking:
        if time.ticks_diff(self.s2_fall, self.s1_edge) < BLANK_US:
          return
        self.blanking = False
      if w < PULSE_US:
        # kiesschijf wound up or the other side hung up: decided later
        if not self.pulses:
          self.short = True
          self.short_at = t
      elif w < PULSE_MAX_US:
        self.short = False
        self.pulses += 1
        self.last_pulse = t
        self._emit('pulse', self.pulses)
    else:
      # op de haak: S2 can only be bellen (or the pulse from opnemen)
      if w < RING_US:
        return
      if self.ring_cand and not self.burst:
        self.burst = True
        if not self.ringing:
          self.ringing = True
          self._emit('ringing')
        self._emit('ring_on')
      self.ring_cand = True
      self.last_ring = t
