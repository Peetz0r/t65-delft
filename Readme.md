# T65 Delft

This is a transparent phone built in 1986, but the design (except the transparency) is from 1965.

More information about this phone model here: https://www.matilo.eu/de-telefoons/1960-1975-plastictijdperk/ptt-t65/ptt-t65-delft/

I added an [RP2040 "Zero"](https://www.waveshare.com/wiki/RP2040-Zero) and 10 neopixel RGB leds. Earlier it had an [ESP32-C3 "Super Mini"](https://www.espboards.dev/esp32/esp32-c3-super-mini/) and only 8 neopixels. It runs micropython because it turns out I didn't actually like WLED and I also don't like writing C(++) when I don't have to.

## Other related hardware

* Dialor2 pule-tone converter (from aliexpress)
* Cisco SPA112 ATA
* [TP-Link TL-WR902AC v3](https://openwrt.org/toh/tp-link/tl-wr902ac_v3) (running OpenWRT) router (used as wifi client)

## POIDH
![T65 Delft with neopixels](/images/P1060529.JPG)
![T65 Delft with neopixels](/images/P1060523.JPG)

T65 Delft with neopixels

![Entire setup](/images/P1070027.JPG)

Complete wireless RGB transparent rotary phone setup

![bell with neopixels](/images/PXL_20250820_215804123.jpg)

Detail of T65 bell with neopixels shining on it

![wiring compatiment](/images/PXL_20250820_220914459.jpg)

T65 wiring compartment with RP2040 Zero hiding inside. It barely fits, only because part of the edge of the board is filed off. That's also the only side with 5V pads and we need those. Janky soldering ensues. The cable passtrough happens to be the right size for USB-C.