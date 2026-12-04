import neopixel, time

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

s1 = machine.Pin(5, machine.Pin.IN, machine.Pin.PULL_UP)
s2 = machine.Pin(6, machine.Pin.IN, machine.Pin.PULL_UP)

s1.irq(lambda t: print(time.ticks_us()/1e6, "S1 flank"), machine.Pin.IRQ_RISING | machine.Pin.IRQ_FALLING)
s2.irq(lambda t: print(time.ticks_us()/1e6, "S2 flank"), machine.Pin.IRQ_RISING | machine.Pin.IRQ_FALLING)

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
while True:
  for t in range(rs*6):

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

    print(s1.value(), s2.value())

    neo.write()
    time.sleep_ms(10)
