import machine, neopixel, time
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
in_call = ph.hook == 1  # hoorn opgenomen: main animation with red and green swapped
t = 0

while True:
  for name, arg in ph.poll():
    print(time.ticks_ms(), name, arg)
    if name == 'dial_start' or name == 'pulse':
      dial_lit = 0 if name == 'dial_start' else min(arg, len(dial_ring))
      dial_hold = False
    elif name == 'digit':
      dial_hold = True
      dial_until = time.ticks_add(time.ticks_ms(), dial_hold_ms)
    elif name == 'onhook':
      in_call = False
      if dial_lit >= 0:
        dial_lit = -1
        dim = 0
    elif name == 'ring_on':
      ring_on = True
    elif name == 'ring_off' or name == 'ring_stop':
      ring_on = False
    elif name == 'offhook':
      ring_on = False
      in_call = True

  if dial_hold and time.ticks_diff(time.ticks_ms(), dial_until) >= 0:
    dial_hold = False
    dial_lit = -1
    dim = 0

  if dial_lit >= 0:
    for i in range(len(dial_ring)):
      neo[dial_ring[i]] = dial_color if i < dial_lit else (0, 0, 0)
  elif ring_on:
    neo.fill(ring_colors[ph.s2.value()])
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
    if in_call:
      for i in range(len(neo)):
        r, g, b = neo[i]
        neo[i] = (g, r, b)
    t = (t + 1) % (rs*6)

  neo.write()
  time.sleep_ms(10)
