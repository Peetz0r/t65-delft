import machine, math, neopixel, time
import phone

# mapping from physical space to neopixel order
leds = [
  [4,5],
  [7,6],
  [8,9],
  [3,2],
  [0,1],
]

# "range size", sortof changes the intensity of the animation
rs = 200

# "dim size", length of main animation fade-in
ds = 500

neo = neopixel.NeoPixel(machine.Pin.board.GP28, len(leds) * len(leds[0]))
neo2 = neopixel.NeoPixel(machine.Pin.board.GP16, 1)

# phone line sensors: S1 (haak) on GPIO5, S2 (bel / kiespulsen) on GPIO6
ph = phone.Phone(5, 6)

# the leds in kiesschijf order: starting at the front-right led,
# counter-clockwise seen from above. leds[0] is the front pair, the first
# led of each pair is on the right (red, port side).
dial_ring = [pair[0] for pair in leds] + [pair[1] for pair in reversed(leds)]
dial_color = (255, 255, 127)

# how long the dialed digit stays visible before fading back to the main animation
dial_hold_ms = 1500

# bellen: all leds yellow, 100% while the ring current flows, 60% otherwise,
# so the leds flicker along with the actual ring frequency
ring_color = (255, 220, 0)
ring_low = 0.6
ring_colors = (ring_color, tuple(int(v * ring_low) for v in ring_color))

# between ring bursts the yellow fades down to 20% in 200 ms
ring_gap_level = 0.2
ring_gap_fade_ms = 200

# hoorn naast de haak: opgenomen this long without dialing or answering
# gives a slow red pulse
offhook_warn_ms = 30000
warn_color = (255, 0, 0)
warn_period_ms = 2000

# short bright rainbow on opleggen and on answering a call,
# fading out during the last part
rainbow_ms = 2000
rainbow_fade_ms = 500
rainbow_turn_ms = 1000   # time for one turn around the circle

# call animation: same slow fade as the main animation, but in warm colors
# (the opposite of the cool main animation), and instead of a front to
# back offset the colors slowly turn around the circle, counter-clockwise
call_palette = [
  (255, 140,   0),  # amber
  (255,  80,   0),  # orange
  (255,  40,  30),  # coral
  (255,  20,  90),  # rose
  (220,  30, 130),  # pink
  (255, 110,  40),  # peach
]

def call_color(t2):
  seg = rs*6 // len(call_palette)
  a = call_palette[t2 // seg]
  b = call_palette[(t2 // seg + 1) % len(call_palette)]
  f = (t2 % seg) / seg
  return (d(a[0] + (b[0]-a[0])*f), d(a[1] + (b[1]-a[1])*f), d(a[2] + (b[2]-a[2])*f))

def scale(c, f):
  return (int(c[0]*f), int(c[1]*f), int(c[2]*f))

# fully saturated color for hue h, 0..767
def wheel(h):
  h %= 768
  if h < 256:
    return (255-h, h, 0)
  if h < 512:
    return (0, 511-h, h-256)
  return (h-512, 0, 767-h)

# startup animation 1: green/red back to front
for pair in reversed(leds):
  for v in [255, 0, 255, 0, 128]:
    neo[pair[0]] = (v, 0, 0)
    neo[pair[1]] = (0, v, 0)
    neo.write()
    time.sleep_ms(50)
  time.sleep_ms(150)

time.sleep_ms(200)

# startup animation 2: quick circles
for n in range(3):
  for pair in leds:
    for pair2 in leds:
      for led in pair2:
        neo[led] = (0, 0, 0)
    neo[pair[0]] = (127, 255, 255)
    neo.write()
    time.sleep_ms(20)
    
  for pair in reversed(leds):
    for pair2 in leds:
      for led in pair2:
        neo[led] = (0, 0, 0)
    neo[pair[1]] = (255, 255, 127)
    neo.write()
    time.sleep_ms(20)

# reset to black
for pair in leds:
  for led in pair:
    neo[led] = (0, 0, 0)
neo.write()

dim = 0

def d(v):
  return int(dim/ds*v)

# main animation: slow non-rainbow color fade
# it has some shades of purple, cyan, blue and green
# but no primary colors, no red, yellow, orange
#
# while dialing, it is replaced by a partial circle showing the kiespulsen
dial_lit = -1       # number of lit leds while dialing, -1 = not dialing
dial_hold = False   # digit complete, waiting for dial_until
dial_until = 0
ring_on = False     # a ring burst is going on
ringing = False     # incoming call, also between the ring bursts
ring_off_at = 0     # end of the last ring burst
in_call = ph.hook == 1  # hoorn opgenomen: show the call animation
call_active = in_call   # answered or dialed, so no hoorn naast de haak warning
offhook_at = time.ticks_ms()
remote_gone = False     # the other side hung up: same red pulse as hoorn naast de haak
remote_gone_at = 0
rainbow = False
rainbow_at = 0
t = 0

while True:
  now = time.ticks_ms()
  for name, arg in ph.poll():
    print(now, name, arg)
    if name == 'pulse':
      dial_lit = min(arg, len(dial_ring))
      dial_hold = False
      call_active = True
      remote_gone = False
      rainbow = False
    elif name == 'remote_hangup':
      remote_gone = True
      remote_gone_at = now
    elif name == 'digit':
      dial_hold = True
      dial_until = time.ticks_add(now, dial_hold_ms)
    elif name == 'onhook':
      in_call = False
      remote_gone = False
      dial_lit = -1
      dial_hold = False
      rainbow = True
      rainbow_at = now
    elif name == 'ringing':
      ringing = True
    elif name == 'ring_on':
      ring_on = True
    elif name == 'ring_off':
      ring_on = False
      ring_off_at = now
    elif name == 'ring_stop':
      # missed calls are ignored, just go back to the main animation
      ring_on = False
      ringing = False
      dim = 0
    elif name == 'offhook':
      ring_on = False
      ringing = False
      in_call = True
      remote_gone = False
      offhook_at = now
      call_active = arg
      if arg:
        rainbow = True
        rainbow_at = now

  if dial_hold and time.ticks_diff(now, dial_until) >= 0:
    dial_hold = False
    dial_lit = -1
    dim = 0

  if rainbow and time.ticks_diff(now, rainbow_at) >= rainbow_ms:
    rainbow = False
    dim = 0

  if rainbow:
    el = time.ticks_diff(now, rainbow_at)
    f = min(1, (rainbow_ms - el) / rainbow_fade_ms)
    for i in range(len(dial_ring)):
      neo[dial_ring[i]] = scale(wheel(i*768//len(dial_ring) + el*768//rainbow_turn_ms), f)
  elif dial_lit >= 0:
    for i in range(len(dial_ring)):
      neo[dial_ring[i]] = dial_color if i < dial_lit else (0, 0, 0)
  elif ring_on:
    neo.fill(ring_colors[ph.s2.value()])
  elif ringing:
    f = 1 - (1 - ring_gap_level) * time.ticks_diff(now, ring_off_at) / ring_gap_fade_ms
    neo.fill(scale(ring_color, max(ring_gap_level, f)))
  elif in_call and (remote_gone or (not call_active and time.ticks_diff(now, offhook_at) >= offhook_warn_ms)):
    # slow pulse between 10% and 100%
    since = remote_gone_at if remote_gone else offhook_at
    phase = (time.ticks_diff(now, since) % warn_period_ms) / warn_period_ms
    neo.fill(scale(warn_color, 0.55 - 0.45 * math.cos(2 * math.pi * phase)))
  elif in_call:
    dim = min(ds, dim+1)
    for i in range(len(dial_ring)):
      neo[dial_ring[i]] = call_color((t - i*rs*6//len(dial_ring)) % (rs*6))
    t = (t + 1) % (rs*6)
  else:
    dim = min(ds, dim+1)
    for pairn in range(len(leds)):
      for ledn in range(len(leds[0])):
        t2 = (t + pairn*32 + ledn*256) % (rs*6)

        if t2 < rs*1:
          t3 = t2 - rs*0
          neo[leds[pairn][ledn]] = (d(    0), d(255-rs+t3), d(255      ))
        elif t2 < rs*2:
          t3 = t2 - rs*1
          neo[leds[pairn][ledn]] = (d(    0), d(255      ), d(255-t3   ))
        elif t2 < rs*3:
          t3 = t2 - rs*2
          neo[leds[pairn][ledn]] = (d(    0), d(255-t3   ), d(255-rs   ))
        elif t2 < rs*4:
          t3 = t2 - rs*3
          neo[leds[pairn][ledn]] = (d(    0), d(255-rs   ), d(255-rs+t3))
        elif t2 < rs*5:
          t3 = t2 - rs*4
          neo[leds[pairn][ledn]] = (d(   t3), d(255-rs   ), d(255      ))
        elif t2 < rs*6:
          t3 = t2 - rs*5
          neo[leds[pairn][ledn]] = (d(rs-t3), d(255-rs   ), d(255      ))
    t = (t + 1) % (rs*6)

  neo.write()
  time.sleep_ms(10)
