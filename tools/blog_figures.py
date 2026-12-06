"""Figures for blog posts -> docs/figures/blog/ (SVG, and PNG at 2x, in light and dark).
The drawing helpers and the two themes are those of TouchSynth's tools/blog_figures.py, so both sets match.

  system_*        the instrument: controller, voice bus, eight cards, mixer, flash, USB ports, power
  voice_card_*    one voice card: rendered oscillators, PWM DAC, ladder, VCA, pan, and what the MCU controls
  voice_bus_*     how the controller talks to the cards: three lines, the packet, the frame timing (bus.md)
  pan_*           the stereo pan stage: current steering on the VCA's collectors (hw/voice.py, sheet "vca")
  oscillator_*    the digital oscillators: control tick, renderer, error feedback, PWM and filter (dsp.c, spec 3)
  dev_flow_*      from the fork to eight cards playing on their own (dates and times from the commits)

Needs playwright and Edge (only to rasterise the SVGs):  python tools/blog_figures.py
"""
import os
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "docs", "figures", "blog")
THEMES = {
    "light": dict(bg="#FFFFFF", ink="#1B2420", mut="#5B6A62", acc="#1E6B47", cop="#A8601F", fill="#EEF3F0"),
    "dark": dict(bg="#161D1A", ink="#E4EAE6", mut="#97A69E", acc="#5CC08E", cop="#D9955A", fill="#202A26"),
}


class Svg:
    def __init__(self):
        self.o = []

    def wire(self, *pts, cls="w"):
        self.o.append(f'<polyline class="{cls}" points="{" ".join(f"{x},{y}" for x, y in pts)}"/>')

    def dot(self, x, y):
        self.o.append(f'<circle class="dot" cx="{x}" cy="{y}" r="4.5"/>')

    def text(self, x, y, s, anchor="start", cls="v"):
        self.o.append(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{s}</text>')

    # ---- schematic symbols
    def r_h(self, x1, x2, y, val):
        m = (x1 + x2) / 2
        self.wire((x1, y), (m - 28, y)); self.wire((m + 28, y), (x2, y))
        self.o.append(f'<rect class="part" x="{m - 28}" y="{y - 10}" width="56" height="20"/>')
        self.text(m, y - 18, val, "middle")

    def r_v(self, x, y1, y2, val):
        m = (y1 + y2) / 2
        self.wire((x, y1), (x, m - 28)); self.wire((x, m + 28), (x, y2))
        self.o.append(f'<rect class="part" x="{x - 10}" y="{m - 28}" width="20" height="56"/>')
        self.text(x + 18, m + 5, val)

    def c_v(self, x, y1, y2, val):
        m = (y1 + y2) / 2
        self.wire((x, y1), (x, m - 5)); self.wire((x, m + 5), (x, y2))
        self.wire((x - 15, m - 5), (x + 15, m - 5), cls="w plate"); self.wire((x - 15, m + 5), (x + 15, m + 5), cls="w plate")
        self.text(x + 22, m + 5, val)

    def c_h(self, x1, x2, y, val):
        m = (x1 + x2) / 2
        self.wire((x1, y), (m - 5, y)); self.wire((m + 5, y), (x2, y))
        self.wire((m - 5, y - 15), (m - 5, y + 15), cls="w plate"); self.wire((m + 5, y - 15), (m + 5, y + 15), cls="w plate")
        self.text(m, y - 24, val, "middle")

    def gnd(self, x, y):
        for i, hw in enumerate((14, 9, 4)):
            self.wire((x - hw, y + 6 * i), (x + hw, y + 6 * i))

    def opamp(self, x, y_top, y_bot, top_sign, flip=False, label=None):
        """Inputs at (x, y_top) and (x, y_bot); output at (x + 100, middle), or (x - 100, middle) if flipped."""
        m, d = (y_top + y_bot) / 2, (-1 if flip else 1)
        self.o.append(f'<polygon class="part" points="{x},{m - 60} {x},{m + 60} {x + 100 * d},{m}"/>')
        signs = ("+", "\u2212") if top_sign == "+" else ("\u2212", "+")
        anchor = "end" if flip else "start"
        self.text(x + 9 * d, y_top + 6, signs[0], anchor, "sg"); self.text(x + 9 * d, y_bot + 6, signs[1], anchor, "sg")
        if label:
            self.text(x + 26 * d, m + 5, label, anchor, "in")

    def npn(self, bx, by, flip=False):
        """Base lead ends at (bx, by); collector at (bx +- 50, by - 30), emitter at (bx +- 50, by + 30)."""
        d = -1 if flip else 1
        self.wire((bx, by), (bx + 20 * d, by))
        self.wire((bx + 20 * d, by - 20), (bx + 20 * d, by + 20), cls="w plate")
        self.wire((bx + 20 * d, by - 9), (bx + 50 * d, by - 30)); self.wire((bx + 20 * d, by + 9), (bx + 50 * d, by + 30))
        self.o.append(f'<polygon class="dot" points="{bx + 50 * d},{by + 30} {bx + 36 * d},{by + 27} {bx + 42 * d},{by + 17}"/>')

    def isource(self, x, y):
        """Current source (arrow down), circle centred at (x, y), terminals at y - 22 and y + 22."""
        self.o.append(f'<circle class="part" cx="{x}" cy="{y}" r="22"/>')
        self.wire((x, y - 12), (x, y + 4))
        self.o.append(f'<polygon class="dot" points="{x - 6},{y + 2} {x + 6},{y + 2} {x},{y + 13}"/>')

    def sbox(self, x1, x2, yc, title, h=60):
        self.o.append(f'<rect class="part" x="{x1}" y="{yc - h / 2}" width="{x2 - x1}" height="{h}" rx="4"/>')
        self.text((x1 + x2) / 2, yc + 5, title, "middle", "bs")

    def nmos_h(self, x, y):
        """Channel between (x - 18, y) and (x + 18, y); gate lead ends at (x, y - 40)."""
        self.wire((x - 18, y), (x - 18, y - 16)); self.wire((x + 18, y), (x + 18, y - 16))
        self.wire((x - 26, y - 16), (x + 26, y - 16), cls="w plate")
        self.wire((x - 20, y - 25), (x + 20, y - 25), cls="w plate")
        self.wire((x, y - 25), (x, y - 40))

    def arrow_down(self, x, y):
        self.o.append(f'<polygon class="cop" points="{x - 7},{y - 8} {x + 7},{y - 8} {x},{y + 8}"/>')

    # ---- block diagram
    def box(self, x1, x2, yc, title, sub, h=70):
        self.o.append(f'<rect class="part" x="{x1}" y="{yc - h / 2}" width="{x2 - x1}" height="{h}" rx="5"/>')
        m = (x1 + x2) / 2
        self.text(m, yc - 3, title, "middle", "bt"); self.text(m, yc + 18, sub, "middle", "n")

    def arrow(self, *pts, cls="w", head="dot"):
        """Polyline with an arrowhead at its end (last segment horizontal or vertical)."""
        (xa, ya), (xb, yb) = pts[-2], pts[-1]
        dx, dy = (xb > xa) - (xb < xa), (yb > ya) - (yb < ya)
        self.wire(*pts[:-1], (xb - 9 * dx, yb - 9 * dy), cls=cls)
        px, py = -dy, dx
        self.o.append(f'<polygon class="{head}" points="{xb},{yb} {xb - 13 * dx + 6 * px},{yb - 13 * dy + 6 * py} '
                      f'{xb - 13 * dx - 6 * px},{yb - 13 * dy - 6 * py}"/>')


def page(s, c, w, h):
    css = f"""
    text{{font-family:"Segoe UI",Arial,Helvetica,sans-serif;fill:{c['ink']}}}
    .w{{fill:none;stroke:{c['ink']};stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}}
    .plate{{stroke-width:3.4}}
    .ctl{{stroke:{c['cop']}}} .dashed{{stroke-dasharray:7 6}}
    .part{{fill:{c['fill']};stroke:{c['ink']};stroke-width:2.2;stroke-linejoin:round}}
    .dot{{fill:{c['ink']}}}
    .ax{{fill:none;stroke:{c['mut']};stroke-width:1.5}} .dash{{stroke-dasharray:5 5}}
    .saw{{fill:none;stroke:{c['acc']};stroke-width:3;stroke-linejoin:round}}
    .v{{font-size:16px}}
    .n{{font-size:15px;fill:{c['mut']}}}
    .net{{font-size:16px;font-weight:600;fill:{c['acc']}}}
    .bt{{font-size:19px;font-weight:600;fill:{c['acc']}}}
    .sg{{font-size:19px;font-weight:600}}
    .in{{font-size:13px;fill:{c['mut']}}}
    .bs{{font-size:15px;font-weight:600}}
    .grp{{fill:none;stroke:{c['mut']};stroke-width:1.5;stroke-dasharray:6 5}}
    .h{{font-size:15px;font-weight:700;letter-spacing:1.6px;fill:{c['cop']}}}
    .cop{{fill:{c['cop']};font-size:16px;font-weight:600}}
    """
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<style>{css}</style><rect width="{w}" height="{h}" fill="{c["bg"]}"/>' + "".join(s.o) + "</svg>")


def rect(s, x1, y1, x2, y2, cls="part", rx=5):
    s.o.append(f'<rect class="{cls}" x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" rx="{rx}"/>')


def box3(s, x1, x2, yc, title, l1, l2, h=86):
    """A block with a title and two lines of detail."""
    rect(s, x1, yc - h / 2, x2, yc + h / 2)
    m = (x1 + x2) / 2
    s.text(m, yc - 12, title, "middle", "bt"); s.text(m, yc + 10, l1, "middle", "n"); s.text(m, yc + 30, l2, "middle", "n")


# --------------------------------------------------------------------------------------------------- system
def system_svg(c):
    s = Svg()
    s.text(30, 44, "TOUCHSYNTH POLY: ONE CONTROLLER, EIGHT VOICES", cls="h")
    s.text(30, 68, "the controller turns MIDI into timed events for the cards; every card is a complete analog voice", cls="n")
    # sources
    box3(s, 30, 250, 170, "Computer", "USB-MIDI: notes, programs", "CDC: console, storing pieces")
    box3(s, 30, 250, 330, "USB keyboard", "USB-A host port", "(not yet brought up)")
    s.arrow((250, 170), (340, 170)); s.text(295, 160, "USB-C", "middle", "in")
    s.arrow((250, 330), (340, 330)); s.text(295, 320, "USB-A", "middle", "in")
    # controller
    rect(s, 340, 110, 680, 410)
    s.text(510, 145, "CH32V203 controller", "middle", "bt")
    for i, t in enumerate(("144 MHz from an 8 MHz crystal", "USB device and USB host", "parts, voice allocation, stealing",
                           "frame clock: one frame per ms", "player for stored pieces", "programs the cards (SWIO)")):
        s.text(510, 178 + 26 * i, t, "middle", "n")
    # flash and shift register below the controller
    box3(s, 340, 500, 500, "SPI flash", "2 MB, 15 pieces", "plays without a PC", h=80)
    box3(s, 520, 680, 500, "74HC595", "one reset line", "per slot", h=80)
    s.arrow((420, 410), (420, 460)); s.arrow((600, 410), (600, 460))
    s.text(510, 438, "SPI1, shared", "middle", "in")
    # the bus lines
    xs, xe = 680, 935
    lines = ((225, "BCAST", "1 Mbaud broadcast", 1), (275, "RETURN", "open drain, asked card only", -1),
             (325, "SYNC", "2 µs pulse every 1 ms", 1), (375, "SWIO × 8", "programming, one per slot", 1))
    for y, name, sub, d in lines:
        if d > 0:
            s.arrow((xs, y), (xe, y))
        else:
            s.arrow((xe, y), (xs, y))
        s.text(xs + 14, y - 10, name, cls="net"); s.text(xs + 14, y + 22, sub, cls="in")
    s.arrow((680, 500), (800, 500), (800, 415), (935, 415))
    s.text(814, 442, "NRST × 8", cls="net"); s.text(814, 466, "reset, enumeration", cls="in")
    # the card stack
    for k in range(7, -1, -1):
        dx, dy = 10 * k, -10 * k
        rect(s, 935 + dx, 200 + dy, 1145 + dx, 440 + dy)
    s.text(1040, 240, "Voice cards 1–8", "middle", "bt")
    for i, t in enumerate(("CH32V006: oscillators", "PWM DAC, 187.5 kHz", "ladder filter, VCA", "stereo pan", "50 × 50 mm")):
        s.text(1040, 270 + 24 * i, t, "middle", "n")
    # audio to the mixer
    s.arrow((1215, 300), (1290, 300)); s.text(1252, 288, "L, R × 8", "middle", "in")
    box3(s, 1290, 1470, 300, "Mixer", "two summing buses", "0.357 per card", h=96)
    s.arrow((1380, 348), (1380, 450)); s.text(1394, 440, "LINE OUT", cls="net"); s.text(1394, 462, "3.5 mm stereo", cls="n")
    # power
    rect(s, 30, 570, 1470, 640, cls="grp")
    s.text(50, 600, "Power", cls="bs")
    s.text(50, 624, "5 V from USB-C through a polyfuse and a TVS to every slot (about 110 mA with eight voices) · "
                    "3.3 V LDO for the controller, flash and shift register · each card makes its own 3.3 V", cls="n")
    return page(s, c, 1500, 660)


# ----------------------------------------------------------------------------------------------- voice card
def voice_card_svg(c):
    s = Svg()
    s.text(30, 44, "ONE VOICE CARD", cls="h")
    s.text(30, 68, "the microcontroller computes the oscillators; filter, amplifier and pan are analog", cls="n")
    ya, yr, ym = 170, 300, 440
    xs = [(30, 210), (260, 440), (490, 670), (720, 880), (930, 1110), (1160, 1340)]
    s.box(*xs[0], ya, "PWM DAC", "187.5 kHz, 7 bit", h=78)
    s.box(*xs[1], ya, "Reconstruction", "2 poles, 31 kHz", h=78)
    s.box(*xs[2], ya, "Ladder VCF", "4 poles, 24 dB/oct", h=78)
    s.box(*xs[3], ya, "Output amp", "gain 11", h=78)
    s.box(*xs[4], ya, "VCA", "differential pair", h=78)
    s.box(*xs[5], ya, "Pan", "current steering", h=78)
    for (a, b), (cc, d) in zip(xs, xs[1:]):
        s.arrow((b, ya), (cc, ya))
    s.arrow((1340, ya - 20), (1420, ya - 20)); s.text(1430, ya - 15, "L", cls="net")
    s.arrow((1340, ya + 20), (1420, ya + 20)); s.text(1430, ya + 25, "R", cls="net")
    s.text(1460, ya + 70, "to the", "middle", "n"); s.text(1460, ya + 90, "backplane", "middle", "n")
    # resonance feedback
    s.dot(905, ya)
    s.arrow((905, ya), (905, yr), (820, yr))
    s.box(620, 820, yr, "Resonance", "feedback gain", h=64)
    s.arrow((620, yr), (600, yr), (600, ya + 39))
    # control from the MCU
    for x, top, lab in ((120, ya + 39, ("audio samples", "TIM2 CH2")), (540, ya + 39, ("CV_CUT",)),
                        (720, yr + 32, ("CV_RES",)), (1020, ya + 39, ("CV_VCA", "8-bit trim")),
                        (1250, ya + 39, ("CV_PAN",))):
        s.arrow((x, ym), (x, top), cls="w ctl", head="cop")
        for i, t in enumerate(lab):
            s.text(x + 12, ym - 40 + 20 * i + (10 if len(lab) == 1 else 0), t, cls="cop")
    s.dot(1390, ya - 20)
    s.arrow((1390, ya - 20), (1390, ym), cls="w ctl dashed", head="cop")
    s.text(1402, ym - 40, "loopback (L)", cls="cop"); s.text(1402, ym - 20, "to the ADC", cls="cop")
    rect(s, 30, ym, 1440, ym + 96)
    s.text(50, ym + 34, "CH32V006 microcontroller, 48 MHz", cls="bt")
    s.text(50, ym + 58, "renders up to three oscillators, noise, FM or resonator drums, one sample per carrier period · "
                        "envelopes, LFOs, glide at 1 kHz", cls="n")
    s.text(50, ym + 80, "TIM1: four filtered PWM control voltages · calibrates its own filter and VCA through the loopback · "
                        "PLAY and STAT LEDs", cls="n")
    # the bus
    s.arrow((1540, ym + 48), (1440, ym + 48)); s.text(1550, ym + 30, "voice bus", cls="net")
    s.text(1550, ym + 52, "BCAST, RETURN,", cls="n"); s.text(1550, ym + 72, "SYNC, NRST, SWIO", cls="n")
    return page(s, c, 1700, ym + 120)


# ------------------------------------------------------------------------------------------------ voice bus
def voice_bus_svg(c):
    s = Svg()
    s.text(30, 44, "THE VOICE BUS", cls="h")
    s.text(30, 68, "three shared lines; every event carries the frame in which all cards execute it", cls="n")
    # ---- topology
    rect(s, 30, 110, 250, 330)
    s.text(140, 150, "Controller", "middle", "bt")
    for i, t in enumerate(("USART3 TX", "USART3 RX", "TIM1 CH1")):
        s.text(140, 192 + 55 * i, t, "middle", "n")
    ys = {"BCAST": 187, "RETURN": 242, "SYNC": 297}
    xc = [430 + 140 * k for k in range(8)]
    for name, y in ys.items():
        s.wire((250, y), (xc[-1] + 50, y))
        s.text(262, y - 10, name, cls="net")
    s.text(262, 210, "1 Mbaud, to all", cls="in"); s.text(262, 265, "1 kΩ pull-up", cls="in"); s.text(262, 320, "1 kHz", cls="in")
    for k, x in enumerate(xc):
        for j, (name, y) in enumerate(ys.items()):
            xx = x - 30 + 30 * j
            s.dot(xx, y)
            if name == "RETURN":
                s.arrow((xx, 380), (xx, y + 8))
            else:
                s.arrow((xx, y), (xx, 380))
        rect(s, x - 55, 380, x + 55, 440)
        s.text(x, 417, f"card {k + 1}", "middle", "bs")
    s.text(430 - 55, 470, "cards listen to BCAST; only the card that was asked answers on RETURN (open drain); "
                          "the rising SYNC edge starts each frame", cls="n")
    # ---- packet
    yp = 540
    s.text(30, yp - 22, "A PACKET", cls="h")
    cells = (("dst", "card bitmask", 110), ("type", "NOTE_ON, CTRL, …", 150), ("frame", "when to execute", 150),
             ("payload", "pitch, velocity, …", 260), ("crc8", "", 90), ("0x00", "end", 90))
    x = 30
    for name, sub, w in cells:
        rect(s, x, yp, x + w, yp + 52, rx=3)
        s.text(x + w / 2, yp + 33, name, "middle", "bs")
        s.text(x + w / 2, yp + 76, sub, "middle", "in")
        x += w
    s.text(x + 30, yp + 22, "COBS-coded: the only zero byte ends the packet,", cls="n")
    s.text(x + 30, yp + 44, "so a card finds the next packet after any error", cls="n")
    s.text(x + 30, yp + 66, "an eight-note chord fits in one frame (87 bytes)", cls="n")
    # ---- timing
    yt = 720
    s.text(30, yt - 30, "TIMING", cls="h")
    x0, fw = 140, 150
    s.text(x0 - 14, yt + 25, "SYNC", "end", "net")
    for k in range(9):
        x = x0 + fw * k
        s.wire((x, yt + 30), (x, yt), (x + 4, yt), (x + 4, yt + 30), (x + fw, yt + 30) if k < 8 else (x + 4, yt + 30))
        if k < 8:
            s.text(x + fw / 2, yt + 56, ("a", "a+1", "a+2", "a+3", "a+4", "a+5", "a+6", "a+7")[k], "middle", "in")
    s.text(x0 - 14, yt + 60, "frame", "end", "in")
    ye = yt + 110
    # events
    xa = x0 + 60
    s.arrow((xa, ye + 70), (xa, ye + 8), cls="w ctl", head="cop"); s.text(xa, ye + 92, "MIDI note", "middle", "cop")
    s.text(xa, ye + 112, "arrives", "middle", "cop")
    rect(s, x0 + fw + 20, ye - 18, x0 + 2 * fw - 20, ye + 18, rx=3)
    s.text(x0 + 1.5 * fw, ye + 6, "NOTE_ON", "middle", "in")
    s.text(x0 + 1.5 * fw, ye + 48, "sent, stamped", "middle", "n"); s.text(x0 + 1.5 * fw, ye + 68, "frame a+2", "middle", "n")
    xt = x0 + 2 * fw
    s.wire((xt, yt + 30), (xt, ye + 90), cls="w ctl dashed")
    s.text(xt + 10, ye + 6, "every card's tick", cls="cop"); s.text(xt + 10, ye + 26, "runs the note", cls="cop")
    xs_ = x0 + 6 * fw
    s.wire((xs_, yt + 30), (xs_, ye + 90), cls="w ctl dashed")
    s.text(xs_ + 10, ye + 6, "sound at the outputs", cls="cop"); s.text(xs_ + 10, ye + 26, "of all eight cards", cls="cop")
    # brackets
    yb = ye + 130
    for xa_, xb_, lab, sub in ((x0, xt, "L = 2 frames", "send and parse"), (xt, xs_, "D = 4 frames", "render ahead of the DAC")):
        s.arrow((xa_ + (xb_ - xa_) / 2, yb), (xa_ + 4, yb)); s.arrow((xa_ + (xb_ - xa_) / 2, yb), (xb_ - 4, yb))
        s.text((xa_ + xb_) / 2, yb + 26, lab, "middle", "bs"); s.text((xa_ + xb_) / 2, yb + 46, sub, "middle", "in")
    s.text(x0 + 8 * fw + 40, ye + 6, "6–7 ms from MIDI to sound,", cls="bs")
    s.text(x0 + 8 * fw + 40, ye + 28, "the same on every card:", cls="n")
    s.text(x0 + 8 * fw + 40, ye + 50, "a chord starts within a few", cls="n")
    s.text(x0 + 8 * fw + 40, ye + 72, "microseconds on all voices", cls="n")
    return page(s, c, 1600, yb + 80)


# ------------------------------------------------------------------------------------------------------ pan
def pan_svg(c):
    s = Svg()
    s.text(30, 44, "STEREO PAN BY CURRENT STEERING", cls="h")
    s.text(30, 68, "each collector current of the VCA splits between a left and a right transistor", cls="n")
    s.text(30, 90, "PAN_B against VREF sets the split: right share = 1 / (1 + exp(−(PAN_B − VREF) / VT)), "
                   "so ±150 mV covers hard left to hard right", cls="n")
    # VCA pair
    s.text(282, 545, "audio", "end", "net"); s.text(282, 566, "from the filter", "end", "n")
    s.wire((290, 540), (350, 540)); s.npn(350, 540); s.text(350, 600, "QA1", "middle", "in")
    s.npn(950, 540, flip=True); s.wire((950, 540), (1000, 540)); s.text(1008, 545, "bias + trim", cls="net")
    s.text(950, 600, "QA2", "middle", "in")
    s.wire((400, 570), (400, 600), (900, 600), (900, 570)); s.dot(650, 600)
    s.wire((650, 600), (650, 628)); s.isource(650, 650); s.wire((650, 672), (650, 690)); s.gnd(650, 690)
    s.text(682, 655, "tail current = CV_VCA (the VCA gain)", cls="cop")
    s.text(650, 540, "VCA", "middle", "bt"); s.text(650, 562, "differential pair", "middle", "n")
    # steering pairs
    for xq, tag in ((400, "1"), (900, "2")):
        xl, xr = xq - 60, xq + 60
        s.npn(xl - 50, 420); s.npn(xr + 50, 420, flip=True)
        s.wire((xl, 450), (xl, 470), (xr, 470), (xr, 450)); s.dot(xq, 470); s.wire((xq, 470), (xq, 510))
        s.wire((xl - 50, 420), (xl - 70, 420)); s.text(xl - 76, 425, "VREF", "end", "net")
        s.wire((xr + 50, 420), (xr + 70, 420)); s.text(xr + 76, 425, "PAN_B", cls="net")
        for x, side in ((xl, "L"), (xr, "R")):
            s.dot(x, 340); s.r_v(x, 220, 340, "4.7k"); s.wire((x, 340), (x, 390))
            s.text(x, 210, "VA", "middle", "net")
            s.wire((x, 340), (x - 24 if side == "L" else x + 24, 340))
            s.text(x - 30 if side == "L" else x + 30, 345, side + tag, "end" if side == "L" else "start", "cop")
    # difference amplifiers
    rect(s, 1150, 180, 1560, 260)
    s.text(1170, 212, "L difference amp, gain 3", cls="bs"); s.text(1170, 240, "LINE OUT L = 3 × (L2 − L1) around VREF", cls="n")
    rect(s, 1150, 290, 1560, 370)
    s.text(1170, 322, "R difference amp, gain 3", cls="bs"); s.text(1170, 350, "LINE OUT R = 3 × (R2 − R1) around VREF", cls="n")
    # pan bias network
    yb = 560
    s.text(1150, yb - 26, "PAN BIAS", cls="h")
    s.text(1150, yb + 5, "PWM_PAN", cls="net"); s.text(1150, yb + 26, "TIM2 CH1", cls="n")
    s.r_h(1240, 1360, yb, "27k"); s.wire((1360, yb), (1500, yb)); s.dot(1400, yb); s.dot(1470, yb)
    s.text(1510, yb + 5, "PAN_B", cls="net")
    s.r_v(1400, yb, yb + 100, "3k"); s.text(1400, yb + 122, "VREF", "middle", "net")
    s.c_v(1470, yb, yb + 100, "1µ"); s.gnd(1470, yb + 100)
    s.r_v(1400, yb - 110, yb, ""); s.text(1418, yb - 50, "24k", cls="v"); s.text(1400, yb - 120, "+3.3 V", "middle", "net")
    s.text(1150, yb + 170, "PAN_B = VREF − 143 … +149 mV;", cls="n")
    s.text(1150, yb + 192, "a firmware table maps the pan position", cls="n")
    s.text(1150, yb + 214, "to the PWM for a constant-power law", cls="n")
    return page(s, c, 1640, 800)


# ----------------------------------------------------------------------------------------------- oscillator
def oscillator_svg(c):
    s = Svg()
    s.text(30, 44, "DIGITAL OSCILLATORS ON A PWM DAC", cls="h")
    s.text(30, 68, "software makes the waveform one carrier period at a time; the analog filter does the rest", cls="n")

    def row(y, title, sub, boxes):
        s.text(30, y - 84, title, cls="h"); s.text(30 + 11 * len(title) + 20, y - 84, sub, cls="n")
        for i, (x1, x2, t, a, b) in enumerate(boxes):
            box3(s, x1, x2, y, t, a, b)
            if i:
                s.arrow((boxes[i - 1][1], y), (x1, y))

    y1, y2, y3 = 200, 410, 620
    row(y1, "CONTROL TICK, 1 KHZ", "the SYNC interrupt, the same instant on every card",
        ((30, 300, "Bus events", "notes, controllers,", "programs due this frame"),
         (350, 620, "Modulation", "envelopes, LFOs, glide,", "velocity, pitch bend"),
         (670, 960, "Voice state", "phase steps, levels, gate", "→ queue, used D frames later"),
         (1010, 1300, "Control voltages", "cutoff, resonance, VCA, pan", "→ TIM1 PWM, also delayed")))
    row(y2, "RENDERER", "the DMA half-transfer interrupt, every 256 carrier periods (1.37 ms)",
        ((30, 300, "Phase accumulators", "up to three saws or pulses", "steps × 187.5 / periods per frame"),
         (350, 620, "polyBLEP", "smooths each wrap;", "pulse = saw − shifted saw"),
         (670, 960, "Error feedback", "second order, (1 − z⁻¹)²:", "noise pushed above 30 kHz"),
         (1010, 1300, "7-bit duty codes", "into a DMA ring", "of 2 × 256 periods")))
    row(y3, "HARDWARE", "no CPU involved",
        ((30, 300, "TIM2 CH2", "centre-aligned PWM,", "48 MHz / 256 = 187.5 kHz"),
         (350, 620, "Reconstruction", "Sallen-Key, 2 poles, 31 kHz:", "carrier −74 dB at the line out"),
         (670, 960, "Into the ladder", "240k into the filter input,", "then VCA and pan")))
    s.arrow((815, y1 + 43), (815, y2 - 64), (165, y2 - 64), (165, y2 - 43), cls="w ctl", head="cop")
    s.arrow((1155, y2 + 43), (1155, y3 - 64), (165, y3 - 64), (165, y3 - 43), cls="w ctl", head="cop")
    # side notes
    rect(s, 1350, 140, 1570, 670, cls="grp")
    notes = (("Pitch", "locked to the controller's", "crystal: the phase steps", "follow the measured", "periods per frame"),
             ("Other voices", "noise: one random value", "per period · FM: carrier", "and two modulators at", "46.9 kHz · drums: banks",
              "of resonators at 15.6 kHz"),
             ("Budget", "256 CPU cycles per", "period; three oscillators", "take 31–47"))
    y = 178
    for n in notes:
        s.text(1368, y, n[0], cls="bs"); y += 24
        for t in n[1:]:
            s.text(1368, y, t, cls="n"); y += 21
        y += 22
    return page(s, c, 1600, 700)


# ------------------------------------------------------------------------------------------------- dev flow
def dev_flow_svg(c):
    """Development flow from the fork to eight cards playing on their own (times: commits, local time)."""
    s = Svg()

    def step(x1, x2, yc, when, title, l1, l2, note=()):
        rect(s, x1, yc - 48, x2, yc + 48)
        m = (x1 + x2) / 2
        s.text(x1, yc - 58, when, cls="cop")
        s.text(m, yc - 16, title, "middle", "bt"); s.text(m, yc + 8, l1, "middle", "n"); s.text(m, yc + 28, l2, "middle", "n")
        for i, t in enumerate(note):
            s.text(m, yc + 76 + 20 * i, t, "middle", "cop" if i == 0 else "n")

    # ---- design phase
    s.text(30, 40, "DESIGN · 18–20 OCT", cls="h")
    s.text(1530, 40, "seven weeks from the fork to eight voices playing on their own", "end", "n")
    y1 = 140
    xs = [30 + 255 * i for i in range(6)]
    steps = (("Sun 18 Oct 17:41", "Oscillators in code", "measured on TouchSynth", "board 1: DCO vs PWM DAC"),
             ("18:58", "Simulations", "reconstruction, 5 V core,", "mixer, stereo pan"),
             ("20:34", "Specification", "design document,", "voice bus protocol"),
             ("22:55", "Voice card", "schematic and netlist,", "voice firmware phase 1"),
             ("Mon 19 Oct 22:45", "Backplane", "4-layer PCB; bus and", "USB-MIDI on the bench"),
             ("Tue 20 Oct 12:00", "Order", "host port, effects slot,", "pre-order bench checks"))
    for x, st in zip(xs, steps):
        step(x, x + 215, y1, *st)
    for x in xs[:-1]:
        s.arrow((x + 215, y1), (x + 255, y1))
    s.arrow((1172, y1 + 48), (1172, y1 + 76), (902, y1 + 76), (902, y1 + 48), cls="w ctl", head="cop")
    s.text(1037, y1 + 98, "too little CPU under bus load:", "middle", "cop")
    s.text(1037, y1 + 118, "renderer rewritten, 4–5× faster", "middle", "n")
    # single source of truth
    rect(s, 30, y1 + 140, 1530, y1 + 202, cls="grp")
    s.text(50, y1 + 166, "Python sources hold the parts, values and nets of both boards.", cls="bs")
    s.text(50, y1 + 188, "Scripts turn them into simulation netlists, KiCad schematics, placed and routed PCBs, fab data "
                         "and the report's tables, so the simulated and the built circuit cannot drift apart", cls="n")
    # ---- wait
    yw = 396
    s.arrow((1417, y1 + 48), (1417, y1 + 120), (1545, y1 + 120), (1545, yw), (12, yw), (12, yw + 132), (30, yw + 132),
            cls="w ctl dashed", head="cop")
    s.text(30, yw - 12, "five and a half weeks: boards made and assembled at JLCPCB", cls="cop")
    s.text(1525, yw - 12, "meanwhile: a browser app with an emulator of the instrument", "end", "n")
    # ---- bring-up phase
    s.text(30, yw + 36, "BRING-UP · 28 NOV – 6 DEC", cls="h")
    y2 = yw + 132
    steps = (("Sat 28 Nov", "Voice card 1", "alone on the bench:", "loopback, filter, pan",
              ("pan steered the wrong", "way: fixed in firmware")),
             ("Sat 28 Nov", "Backplane", "3.3 V, then 5 V: clock,", "flash, NRST, USB, mixer",
              ("SYNC hum on the left out:", "a 2 µs pulse removes it")),
             ("Sun 29 Nov 00:17", "Eight cards", "flashed and tested", "through the backplane",
              ("three open corner pins:", "reworked, all eight pass")),
             ("00:50", "Playing live", "Toccata and a suite,", "one take on eight cards",
              ("empty patch slots after", "a card restart: fixed")),
             ("Sun 6 Dec", "Sound and pieces", "velocity, FM, chords;", "Clair de lune, synth-pop",
              ("supply, crosstalk and", "voice stealing checked")),
             ("15:44", "On its own", "pieces in the SPI flash,", "the reset button plays",
              ("then a video", "and the website")))
    for x, st in zip(xs, steps):
        step(x, x + 215, y2, *st)
    for x in xs[:-1]:
        s.arrow((x + 215, y2), (x + 255, y2))
    # ---- who did what
    yb = y2 + 132
    s.wire((30, yb), (1530, yb), cls="ax")
    s.text(30, yb + 30, "HUMAN", cls="h")
    s.text(110, yb + 30, "goals and decisions, soldering and rework, plugging cards, the bench set-up, listening", cls="n")
    s.text(30, yb + 56, "CLAUDE", cls="h")
    s.text(110, yb + 56, "circuits, simulations, layout scripts, firmware, bench measurements through the lab PC, "
                         "tests, music, report and website", cls="n")
    return page(s, c, 1560, yb + 80)


def main():
    os.makedirs(OUT, exist_ok=True)
    figs = (("system", system_svg), ("voice_card", voice_card_svg), ("voice_bus", voice_bus_svg), ("pan", pan_svg),
            ("oscillator", oscillator_svg), ("dev_flow", dev_flow_svg))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        for th, c in THEMES.items():
            for name, fn in figs:
                svg = fn(c)
                with open(os.path.join(OUT, f"{name}_{th}.svg"), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(svg)
                pg = b.new_page(device_scale_factor=2)
                pg.set_content(f'<body style="margin:0">{svg}</body>')
                pg.locator("svg").screenshot(path=os.path.join(OUT, f"{name}_{th}.png"))
                pg.close()
        b.close()
    print("written", OUT)


if __name__ == "__main__":
    main()
