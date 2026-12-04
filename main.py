"""THE WORLD TODAY - Thursday 3 December 2026 in one image.

A deterministic program using only the Python standard library. It
paints a newspaper front page (1024 by 1024 pixels) that sums up the
world's news of Thursday 3 December 2026 and writes it to
/output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png, or ./out/entry.png).

39 dated stories: the Bitcoin crash lead, twelve illustrated cards,
twenty-six one-line briefs, a UTC timeline, a day-in-numbers strip
and a box naming what was deliberately left out because it was first
reported before 3 December. Every story in the main grid happened or
was first reported on 3 December 2026; each carries a source tag,
CONFIRMED (officials or several outlets) or REPORTED (named outlets,
not independently confirmed). Crypto figures are the day's closes as
reported by CoinDesk and the Wall Street Journal; the NSA warning
itself came late on Wednesday, but the crash it set off is Thursday's.

The picture is drawn entirely in code: a PNG encoder built on zlib
and struct, a hand-made 5-by-7 bitmap font stored as row bitmasks,
and small flat vector scenes for each card. No network access, no
files read, no randomness: two runs produce byte-identical output.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

PAPER = (247, 242, 229)
INK = (17, 17, 17)
RED = (176, 30, 36)
NAVY = (28, 74, 118)
DEEP = (14, 38, 64)
GOLD = (184, 134, 12)
GREY = (108, 106, 98)
PALE = (212, 206, 190)
GREEN = (42, 110, 62)
ORANGE = (214, 106, 24)
SKY = (138, 180, 216)
SEA = (52, 110, 150)
SAND = (224, 198, 140)
WHITE = (255, 255, 255)
CREAM = (249, 245, 235)
DARKRED = (118, 18, 22)
TEAL = (16, 108, 102)
PURPLE = (94, 58, 138)


# ------------------------------------------------------------- PNG output

def _crc_chunk(kind, payload):
    blob = struct.pack(">I", len(payload)) + kind + payload
    return blob + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def write_png(path, buf):
    """buf is a flat W*H*3 bytearray; encode it as an 8-bit RGB PNG."""
    raw = bytearray()
    stride = W * 3
    for yy in range(H):
        raw.append(0)
        raw.extend(buf[yy * stride:(yy + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n"
    blob += _crc_chunk(b"IHDR", ihdr)
    blob += _crc_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    blob += _crc_chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)


# ------------------------------------------------------------- the sheet

class Sheet:
    """A 1024x1024 RGB page held as one flat bytearray."""

    def __init__(self):
        self.buf = bytearray(bytes(PAPER) * (W * H))

    def _idx(self, x, y):
        return (y * W + x) * 3

    def dot(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = self._idx(x, y)
            self.buf[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        seg = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = yy * W * 3 + x0 * 3
            self.buf[i:i + len(seg)] = seg

    def hbar(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vbar(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def border(self, x, y, w, h, c, t=1):
        self.hbar(x, y, w, c, t)
        self.hbar(x, y + h - t, w, c, t)
        self.vbar(x, y, h, c, t)
        self.vbar(x + w - t, y, h, c, t)

    def seg(self, x0, y0, x1, y1, c):
        """Bresenham segment between two points."""
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err, x, y = dx + dy, x0, y0
        while True:
            self.dot(x, y, c)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def spot(self, cx, cy, r, c):
        """Filled disc centred on (cx, cy)."""
        for dy in range(-r, r + 1):
            span = int(math.sqrt(max(0, r * r - dy * dy)))
            self.rect(cx - span, cy + dy, 2 * span + 1, 1, c)

    def halo(self, cx, cy, r, c, t=2):
        """Ring of radius r and thickness t."""
        for dy in range(-r, r + 1):
            outer = int(math.sqrt(max(0, r * r - dy * dy)))
            inner = int(math.sqrt(max(0, (r - t) * (r - t) - dy * dy))) \
                if abs(dy) < r - t else 0
            self.rect(cx - outer, cy + dy, outer - inner, 1, c)
            self.rect(cx + inner + 1, cy + dy, outer - inner, 1, c)

    def shade(self, x, y, w, h, top, bottom):
        """Vertical blend from top colour to bottom colour."""
        if h <= 0:
            return
        for i in range(h):
            f = i / max(1, h - 1)
            c = tuple(int(top[k] + (bottom[k] - top[k]) * f) for k in range(3))
            self.rect(x, y + i, w, 1, c)

    def tri(self, pts, c):
        """Fill a simple polygon by horizontal scanlines."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(H, max(ys) + 1)):
            xs = []
            for i in range(len(pts)):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % len(pts)]
                if (ay <= y < by) or (by <= y < ay):
                    xs.append(ax + (y - ay) / (by - ay) * (bx - ax))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.rect(int(xs[j]), y, int(xs[j + 1]) - int(xs[j]) + 1, 1, c)

    def grain(self, x, y, w, h, c, step, seed):
        """Deterministic speckle dots on a hashed grid."""
        for yy in range(y, y + h, step):
            for xx in range(x, x + w, step):
                v = (xx * 374761393 + yy * 668265263 + seed * 974634211) & 0xFFFFFFFF
                v ^= v >> 13
                if v % 7 < 2:
                    self.dot(xx, yy, c)


# ------------------------------------------------------------- 5x7 type
# One glyph = seven row bitmasks, bit 4 = leftmost pixel. Capitals,
# digits and the punctuation the page needs; all copy is uppercase.

FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0F, 0x10, 0x10, 0x10, 0x10, 0x10, 0x0F),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0F, 0x10, 0x10, 0x17, 0x11, 0x11, 0x0E),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x0A, 0x04, 0x04, 0x04, 0x0A, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1E, 0x01, 0x01, 0x0E, 0x01, 0x01, 0x1E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x0E, 0x10, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x02, 0x04, 0x04, 0x04),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x01, 0x0E),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 0x06, 0x06),
    ",": (0, 0, 0, 0, 0x06, 0x06, 0x02),
    ":": (0, 0x06, 0x06, 0, 0x06, 0x06, 0),
    ";": (0, 0x06, 0x06, 0, 0x06, 0x06, 0x02),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x02, 0x04, 0, 0x04),
    "-": (0, 0, 0, 0x1F, 0, 0, 0),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "/": (0x01, 0x01, 0x02, 0x02, 0x04, 0x08, 0x10),
    "%": (0x11, 0x12, 0x02, 0x04, 0x08, 0x09, 0x11),
    "$": (0x04, 0x0F, 0x15, 0x0E, 0x0A, 0x1E, 0x04),
    "+": (0, 0x04, 0x04, 0x1F, 0x04, 0x04, 0),
    "&": (0x06, 0x09, 0x0A, 0x04, 0x15, 0x12, 0x0D),
    "=": (0, 0, 0x1F, 0, 0x1F, 0, 0),
    "*": (0, 0x0A, 0x04, 0x1F, 0x04, 0x0A, 0),
    "'": (0x04, 0x04, 0x02, 0, 0, 0, 0),
    '"': (0x0A, 0x0A, 0x0A, 0, 0, 0, 0),
    ">": (0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02),
    "<": (0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08),
    "~": (0, 0, 0x0B, 0x15, 0, 0, 0),
    "•": (0, 0, 0x0E, 0x0E, 0x0E, 0, 0),
}


def measure(s, scale=1):
    """Pixel width of s at scale (6 px per cell, minus one trailing px)."""
    return len(s) * 6 * scale - scale


def put_text(sh, x, y, s, c=INK, scale=1):
    """Draw s with its top-left corner at (x, y)."""
    cx = x
    for ch in s:
        rows = FONT.get(ch, FONT[" "])
        for r in range(7):
            mask = rows[r]
            for col in range(5):
                if mask & (1 << (4 - col)):
                    sh.rect(cx + col * scale, y + r * scale, scale, scale, c)
        cx += 6 * scale
    return cx


def put_centred(sh, cx, y, s, c=INK, scale=1):
    put_text(sh, cx - measure(s, scale) // 2, y, s, c, scale)


def reflow(s, width):
    """Greedy word wrap to lines of at most `width` characters."""
    out = []
    for raw in s.split("\n"):
        words = raw.split()
        if not words:
            out.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= width:
                cur += " " + w
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def put_lines(sh, x, y, lines, c=INK, scale=1, lh=None):
    """Draw wrapped lines top to bottom; returns y below the last line."""
    if lh is None:
        lh = 7 * scale + 3
    yy = y
    for ln in lines:
        put_text(sh, x, yy, ln, c, scale)
        yy += lh
    return yy


# ------------------------------------------------------------- page blocks

def masthead(sh):
    """Title block, y 12..100."""
    sh.hbar(16, 12, 992, RED, 2)
    put_text(sh, 16, 20, "THURSDAY EDITION", GREY, 1)
    right = "39 DATED STORIES • ALL EVENTS 3 DEC 2026"
    put_text(sh, 1024 - 16 - measure(right, 1), 20, right, GREY, 1)
    put_centred(sh, 512, 32, "THE WORLD TODAY", INK, 6)
    put_centred(sh, 512, 76, "THURSDAY 3 DECEMBER 2026", RED, 2)
    sh.hbar(16, 94, 992, INK, 3)
    sh.hbar(16, 99, 992, INK, 1)


def lead_story(sh, y):
    """Bitcoin crash lead, y..y+152. Returns y below."""
    x, w = 16, 992
    tx, tw = x + 8, 540
    put_text(sh, tx, y + 4, "MARKETS • LEAD STORY", RED, 1)
    put_text(sh, tx, y + 18, "BITCOIN CRASHES", INK, 3)
    put_text(sh, tx, y + 42, "TO A 2-YEAR LOW", INK, 3)
    deck = ("THE NSA WARNS AI BREAKTHROUGHS MAY WEAKEN TODAY'S "
            "ENCRYPTION; AMAZON, APPLE, GOOGLE AND MICROSOFT URGE AN "
            "URGENT SWITCH TO QUANTUM-RESISTANT STANDARDS. BITCOIN "
            "SINKS ~60% BELOW ITS OCTOBER 2025 PEAK.")
    put_lines(sh, tx, y + 68, reflow(deck, 88), INK, 1, 10)
    # right: price chart panel
    ax, aw = 600, 400
    sh.rect(ax, y + 4, aw, 118, CREAM)
    sh.border(ax, y + 4, aw, 118, PALE, 1)
    put_text(sh, ax + 10, y + 10, "BITCOIN, USD - THURSDAY 3 DEC", DEEP, 1)
    # chart frame
    cx0, cy0, cw, ch = ax + 12, y + 26, 376, 62
    sh.border(cx0, cy0, cw, ch, GREY, 1)
    for gy in range(1, 3):
        sh.hbar(cx0 + 1, cy0 + gy * ch // 3, cw - 2, PALE, 1)
    # falling price line, $59,000 -> $51,419
    pts = [(0, 8), (60, 14), (120, 12), (180, 26), (240, 34),
           (300, 44), (376, 54)]
    for i in range(len(pts) - 1):
        sh.seg(cx0 + pts[i][0], cy0 + pts[i][1],
               cx0 + pts[i + 1][0], cy0 + pts[i + 1][1], DARKRED)
    sh.spot(cx0 + 376, cy0 + 54, 3, RED)
    put_text(sh, cx0 + 4, cy0 + 2, "$59,000", GREY, 1)
    put_text(sh, cx0 + cw - 62, cy0 + ch - 10, "$51,419", RED, 1)
    put_text(sh, ax + 10, y + 96, "-12% IN A DAY  •  $170BN WIPED IN 24H", RED, 1)
    put_text(sh, ax + 10, y + 108, "LOWEST SINCE AUG 2024  •  PEAK $126,000+ OCT 2025", INK, 1)
    sh.hbar(x, y + 128, w, RED, 2)
    put_text(sh, x + 8, y + 134,
             "CONFIRMED - COINDESK / WSJ / PYMNTS  •  NSA WARNING CAME LATE WEDNESDAY; THE CRASH IS THURSDAY'S",
             GREY, 1)
    return y + 152


def bar(sh, y, label, right=""):
    """Dark section bar; returns y below it."""
    sh.rect(16, y, 992, 18, DEEP)
    put_text(sh, 24, y + 5, label, WHITE, 1)
    if right:
        put_text(sh, 1024 - 24 - measure(right, 1), y + 5, right, SAND, 1)
    return y + 18


def card(sh, x, y, w, h, kicker, head, deck, tag, art):
    """One illustrated card (h=100): art strip, kicker, head, deck, tag."""
    sh.rect(x, y, w, h, CREAM)
    sh.border(x, y, w, h, PALE, 1)
    art(sh, x + 1, y + 1, w - 2, 28)
    put_text(sh, x + 8, y + 32, kicker, RED, 1)
    put_lines(sh, x + 8, y + 42, reflow(head, 25)[:2], INK, 2, 14)
    put_lines(sh, x + 8, y + 74, reflow(deck, 50)[:2], INK, 1, 9)
    put_text(sh, x + 8, y + h - 9, tag, GREY, 1)


def briefs(sh, y, items):
    """Two columns of one-line briefs. Returns y below (y+148)."""
    put_text(sh, 16, y, "MORE TODAY - 26 BRIEFS", RED, 1)
    put_text(sh, 1024 - 16 - measure("ALL FIRST REPORTED 3 DEC 2026", 1), y,
             "ALL FIRST REPORTED 3 DEC 2026", GREY, 1)
    sh.hbar(16, y + 10, 992, RED, 2)
    for i, item in enumerate(items):
        cx = 16 if i < 13 else 516
        cy = y + 16 + (i % 13) * 10
        put_text(sh, cx, cy, "•", RED, 1)
        put_text(sh, cx + 10, cy, item, INK, 1)
    return y + 16 + 13 * 10 + 6


def timeline(sh, y, items):
    """UTC timeline, two rows of five. Returns y below (y+38)."""
    put_text(sh, 16, y, "THE DAY, HOUR BY HOUR (UTC)", RED, 1)
    sh.hbar(16, y + 10, 992, GOLD, 2)
    for i, item in enumerate(items):
        col, row = i % 5, i // 5
        put_text(sh, 16 + col * 199, y + 15 + row * 11, item, INK, 1)
    return y + 15 + 2 * 11 + 4


def numbers(sh, y, items):
    """Day-in-numbers strip: six big figures. Returns y below (y+40)."""
    put_text(sh, 16, y, "THE DAY IN NUMBERS", RED, 1)
    sh.hbar(16, y + 10, 992, RED, 2)
    col_w = 992 // 6
    for i, (big, small) in enumerate(items):
        cx = 16 + i * col_w
        if i:
            sh.vbar(cx - 4, y + 14, 22, PALE, 1)
        put_text(sh, cx + 4, y + 14, big, RED, 2)
        put_text(sh, cx + 4, y + 30, small, INK, 1)
    return y + 40


def leftout(sh, y, lines):
    """Box for stories first reported before 3 Dec."""
    sh.rect(16, y, 992, 32, (232, 222, 200))
    sh.border(16, y, 992, 32, GREY, 1)
    put_text(sh, 24, y + 3, "DATE CHECK - LEFT OUT AS OLDER NEWS:", DARKRED, 1)
    put_lines(sh, 24, y + 13, lines, GREY, 1, 9)
    return y + 32


def footer(sh, y):
    """Sources + legend. y=970: sources 2 lines, legend, rule at 1014."""
    put_lines(sh, 16, y, reflow(
        "SOURCES: REUTERS • AP • WSJ • COINDESK • BBC • JUST SECURITY • "
        "AL JAZEERA • KYIV INDEPENDENT • PIB • WMO • AFP • CNBC • THE "
        "NATIONAL • MYKHEL • APEX SPORTS • BUSINESSWORLD • OPEN "
        "CHRONICLE • HORIZON • NNN • WP/NEWS", 164), GREY, 1, 8)
    put_text(sh, 16, y + 18,
             "LEGEND: CONFIRMED = OFFICIALS OR SEVERAL OUTLETS  •  REPORTED = NAMED OUTLETS  •  ALL 39 STORIES DATED 3 DEC 2026",
             INK, 1)
    sh.hbar(16, 1014, 992, INK, 2)


# ------------------------------------------------------------- card art
# Each scene draws inside a (w x 28) strip at (x, y). Flat vector art.

def art_kyiv(sh, x, y, w, h):
    sh.shade(x, y, w, h, (14, 22, 44), (48, 66, 104))
    sh.grain(x, y, w, 12, WHITE, 9, 3)
    for i, bh in enumerate((10, 16, 8, 20, 12)):
        bx = x + 8 + i * 22
        sh.rect(bx, y + h - bh, 16, bh, (8, 12, 26))
    # shopping centre block + blast
    sh.rect(x + 150, y + 12, 60, 16, (30, 40, 60))
    sh.spot(x + 180, y + 10, 6, GOLD)
    sh.spot(x + 180, y + 10, 3, WHITE)
    sh.seg(x + 180, y + 10, x + 160, y + 2, GOLD)
    sh.seg(x + 180, y + 10, x + 200, y + 2, GOLD)
    # drone cross
    sh.rect(x + 260, y + 6, 9, 1, WHITE)
    sh.rect(x + 264, y + 3, 1, 7, WHITE)
    sh.spot(x + 264, y + 6, 1, RED)


def art_storm(sh, x, y, w, h):
    sh.shade(x, y, w, h, SKY, (206, 224, 236))
    # slanted rain
    for rx in range(x + 6, x + w - 6, 12):
        sh.seg(rx, y + 2, rx - 4, y + 12, NAVY)
    # flooded tents
    for tx in (30, 130, 230):
        sh.tri([(x + tx, y + 26), (x + tx + 16, y + 10), (x + tx + 32, y + 26)],
               WHITE)
        sh.rect(x + tx, y + 26, 32, 2, SEA)
    sh.rect(x, y + 26, w, 2, SEA)


def art_force(sh, x, y, w, h):
    sh.shade(x, y, w, h, (228, 232, 240), (198, 210, 224))
    # base tents in a row
    for tx in (20, 90, 160, 230):
        sh.tri([(x + tx, y + 24), (x + tx + 14, y + 10), (x + tx + 28, y + 24)],
               SAND)
        sh.vbar(x + tx + 13, y + 4, 7, INK, 1)
        sh.rect(x + tx + 14, y + 4, 10, 5, TEAL)
    # "500" badge
    sh.rect(x + 272, y + 4, 40, 18, WHITE)
    sh.border(x + 272, y + 4, 40, 18, INK, 1)
    put_text(sh, x + 276, y + 9, "500", RED, 1)


def art_israel(sh, x, y, w, h):
    sh.shade(x, y, w, h, (236, 230, 214), (218, 208, 186))
    # Knesset dome
    sh.tri([(x + 130, y + 26), (x + 160, y + 4), (x + 190, y + 26)], NAVY)
    sh.rect(x + 120, y + 24, 80, 4, NAVY)
    # two flags, one rising
    for fx, col, fh in ((40, NAVY, 14), (250, RED, 10)):
        sh.vbar(x + fx, y + 26 - fh, fh, INK, 1)
        sh.rect(x + fx + 1, y + 26 - fh, 18, 8, col)
    sh.seg(x + 60, y + 12, x + 130, y + 8, GOLD)


def art_hormuz(sh, x, y, w, h):
    sh.rect(x, y, w, h, SEA)
    # waves
    for wy in (8, 18):
        for wx in range(x + 4, x + w - 4, 24):
            sh.seg(wx, y + wy, wx + 12, y + wy, WHITE)
    # tanker
    sh.rect(x + 100, y + 14, 110, 10, DARKRED)
    sh.rect(x + 120, y + 6, 24, 8, INK)
    sh.rect(x + 190, y + 8, 6, 6, INK)
    # mine: spiked ball + blast
    sh.spot(x + 260, y + 12, 5, INK)
    for a in range(8):
        ang = a * math.pi / 4
        sh.seg(x + 260, y + 12,
               x + 260 + int(8 * math.cos(ang)),
               y + 12 + int(8 * math.sin(ang)), INK)
    sh.spot(x + 260, y + 12, 3, ORANGE)
    sh.spot(x + 260, y + 12, 1, GOLD)


def art_riyadh(sh, x, y, w, h):
    sh.shade(x, y, w, h, (30, 30, 40), (70, 70, 88))
    # tower skyline
    for i, bh in enumerate((18, 24, 14, 20, 12)):
        bx = x + 10 + i * 30
        sh.rect(bx, y + h - bh, 20, bh, (200, 200, 210))
    # missile arc + debris burst on the tallest tower
    sh.seg(x + 40, y + 4, x + 90, y + 8, GOLD)
    sh.seg(x + 90, y + 8, x + 140, y + 4, GOLD)
    sh.spot(x + 145, y + 5, 4, ORANGE)
    sh.spot(x + 145, y + 5, 2, WHITE)
    sh.rect(x + 200, y + 16, 60, 4, GOLD)


def art_nepal(sh, x, y, w, h):
    sh.shade(x, y, w, h, (238, 226, 208), (216, 190, 152))
    sh.tri([(x, y + 28), (x + 80, y + 4), (x + 160, y + 28)], (148, 118, 88))
    sh.tri([(x + 120, y + 28), (x + 220, y + 2), (x + 318, y + 28)],
           (118, 94, 68))
    # river + memorial markers
    sh.rect(x, y + 24, w, 4, SEA)
    for mx in (60, 160, 260):
        sh.vbar(x + mx, y + 12, 10, INK, 1)
        sh.rect(x + mx + 1, y + 12, 8, 5, WHITE)
        sh.spot(x + mx + 4, y + 10, 2, GOLD)


def art_nino(sh, x, y, w, h):
    sh.shade(x, y, w, h, (240, 214, 150), (232, 170, 90))
    # sun with rays
    sh.spot(x + 40, y + 14, 8, GOLD)
    for a in range(8):
        ang = a * math.pi / 4
        sh.seg(x + 40 + int(10 * math.cos(ang)), y + 14 + int(10 * math.sin(ang)),
               x + 40 + int(15 * math.cos(ang)), y + 14 + int(15 * math.sin(ang)),
               GOLD)
    # globe + heat waves
    sh.spot(x + 150, y + 14, 10, SEA)
    sh.spot(x + 147, y + 11, 4, GREEN)
    for wx in (200, 230, 260):
        sh.seg(x + wx, y + 20, x + wx + 4, y + 14, RED)
        sh.seg(x + wx + 4, y + 14, x + wx, y + 8, RED)
    # thermometer
    sh.rect(x + 290, y + 4, 6, 16, WHITE)
    sh.spot(x + 293, y + 22, 4, RED)


def art_india(sh, x, y, w, h):
    sh.shade(x, y, w, h, (232, 214, 180), (214, 192, 150))
    # parliament dome + columns
    sh.tri([(x + 120, y + 26), (x + 160, y + 6), (x + 200, y + 26)], DARKRED)
    sh.rect(x + 110, y + 24, 100, 4, DARKRED)
    for cx in (120, 145, 170, 195):
        sh.vbar(x + cx, y + 16, 8, INK, 2)
    # ballot box
    sh.rect(x + 250, y + 14, 34, 12, NAVY)
    sh.rect(x + 258, y + 10, 18, 4, WHITE)
    put_text(sh, x + 256, y + 17, "850", WHITE, 1)


def art_nobel(sh, x, y, w, h):
    sh.shade(x, y, w, h, (240, 232, 200), (222, 206, 160))
    # medal + ribbon
    sh.tri([(x + 140, y + 4), (x + 160, y + 14), (x + 180, y + 4)], RED)
    sh.halo(x + 160, y + 20, 7, GOLD, 3)
    sh.spot(x + 160, y + 20, 3, GOLD)
    # laurel branches, kept clear of the year text on the left
    for lx, sgn in ((240, 1), (300, -1)):
        for i in range(4):
            sh.spot(x + lx + sgn * i * 6, y + 8 + i * 4, 3, GREEN)
    put_text(sh, x + 24, y + 18, "2026", INK, 1)


def art_chess(sh, x, y, w, h):
    sh.rect(x, y, w, h, (226, 206, 170))
    # board strip
    for i in range(8):
        for j in range(2):
            if (i + j) % 2 == 0:
                sh.rect(x + 20 + i * 14, y + 4 + j * 10, 14, 10, WHITE)
            else:
                sh.rect(x + 20 + i * 14, y + 4 + j * 10, 14, 10, INK)
    # knight-ish piece: base + head
    sh.rect(x + 180, y + 16, 26, 8, INK)
    sh.tri([(x + 186, y + 16), (x + 192, y + 4), (x + 202, y + 16)], INK)
    sh.spot(x + 196, y + 8, 2, GOLD)
    # clock
    sh.halo(x + 260, y + 14, 8, INK, 2)
    sh.seg(x + 260, y + 14, x + 260, y + 8, INK)
    sh.seg(x + 260, y + 14, x + 265, y + 14, INK)


def art_cricket(sh, x, y, w, h):
    sh.rect(x, y, w, h, GREEN)
    for i in range(6):
        sh.rect(x + i * 54, y, 27, h, (52, 128, 74))
    # pitch strip
    sh.rect(x + 120, y + 6, 80, 16, SAND)
    # stumps + bat + ball
    for sx in (126, 132, 138):
        sh.vbar(x + sx, y + 8, 8, GOLD, 2)
    sh.seg(x + 170, y + 8, x + 184, y + 22, (200, 160, 100))
    sh.spot(x + 230, y + 20, 4, RED)
    put_text(sh, x + 250, y + 10, "582", WHITE, 1)


# ------------------------------------------------------------- the day

CARDS = [
    ("UKRAINE WAR • KYIV",
     "KYIV MALL STRIKE KILLS 4 IN DAY OF ATTACKS",
     "AT LEAST 25 DEAD ACROSS UKRAINE; GERMAN EMBASSY DAMAGED, BERLIN SUMMONS ENVOY.",
     "CONFIRMED - KYIV INDEPENDENT / AP", art_kyiv),
    ("GAZA • WINTER STORM",
     "STORM FLOODS 20,000 TENTS IN GAZA CAMPS",
     "HEAVY RAIN + WINDS SWAMP DISPLACED FAMILIES; HOSPITAL WARDS FLOODED TOO.",
     "CONFIRMED - AP", art_storm),
    ("GAZA • STABILISATION FORCE",
     "500 TROOPS COULD DEPLOY IN GAZA IN 60 DAYS",
     "US-LED FORCE WOULD BASE IN RAFAH; IDF KEEPS RIGHT TO HIT IMMINENT THREATS.",
     "CONFIRMED - REUTERS", art_force),
    ("ISRAEL • COALITION",
     "EISENKOT BACK ON TRACK TO OUST NETANYAHU",
     "6 LAWMAKERS BREAK WITH BENNETT, CLEARING A COALITION BID WITH ARAB FACTIONS.",
     "CONFIRMED - JUST SECURITY", art_israel),
    ("IRAN WAR • HORMUZ",
     "TANKER EXPLODES AFTER HITTING SEA MINE",
     "IRGC: SHIP LEFT STRAIT COVERTLY UNDER US AIR COVER VIA 'UNAUTHORISED' ROUTE.",
     "REPORTED - REUTERS / CBS", art_hormuz),
    ("YEMEN • SAUDI ARABIA",
     "HOUTHI MISSILE DEBRIS HITS RIYADH TOWER",
     "INTERCEPTED CRUISE MISSILE'S DEBRIS WOUNDS 4 IN OLAYA DISTRICT OFFICE TOWER.",
     "CONFIRMED - REUTERS", art_riyadh),
    ("NEPAL • FLOOD TOLL",
     "NEPAL DECLARES 3,915 MISSING OFFICIALLY DEAD",
     "AUGUST FLOOD TOLL NOW 5,366; FAMILIES CAN AT LAST GET DEATH CERTIFICATES.",
     "CONFIRMED - AP", art_nepal),
    ("CLIMATE • EL NINO",
     "STRONGEST EL NINO ON RECORD, WMO CONFIRMS",
     "PEAK DUE DEC-JAN; NEAR-100% IT LASTS TO MAR 2027; 49M MORE FACE HUNGER.",
     "CONFIRMED - WMO / BBC", art_nino),
    ("INDIA • PARLIAMENT",
     "INDIA PASSES DELIMITATION: SEATS 543 TO 850",
     "RAJYA SABHA 177-65; 33% WOMEN'S QUOTA; STATES MUST NOW RATIFY THE CHANGE.",
     "CONFIRMED - PIB / REUTERS", art_india),
    ("NORWAY • NOBEL",
     "NOBEL PEACE PRIZE CHIEF AXED BY RULING PARTY",
     "FRYDNES OUT AS COMMITTEE HEAD; TRUMP CALLS IT A 'MASSIVE EMBARRASSMENT'.",
     "CONFIRMED - JUST SECURITY", art_nobel),
    ("CHESS • WORLD TITLE",
     "GUKESH HELD TO A DRAW IN GAME 7 IN GENEVA",
     "CHAMPION CANNOT CONVERT A PROMISING POSITION; SINDAROV DEFENDS RESOLUTELY.",
     "CONFIRMED - MYKHEL", art_chess),
    ("CRICKET • T20 RECORD",
     "ABHISHEK 140 POWERS RECORD 582-RUN THRILLER",
     "PUNJAB 326/7 BEAT MUMBAI; A MEN'S T20 WORLD-RECORD MATCH AGGREGATE.",
     "CONFIRMED - APEX SPORTS", art_cricket),
]

BRIEFS = [
    "GERMANY SUMMONS RUSSIAN ENVOY OVER KYIV EMBASSY DAMAGE",
    "EU AGREES TOUGHER VISA CURBS FOR RUSSIANS ENTERING SCHENGEN",
    "DENMARK + FRANCE TO SIGN NUCLEAR DETERRENCE DECLARATION",
    "MOSCOW SUMMONS UK + FRENCH ENVOYS OVER 'FAKE' CALL TRANSCRIPT",
    "PUTIN LETS EUROPEANS SIT IN ON NEXT UKRAINE TALKS - WITKOFF",
    "UKRAINE HITS TANECO REFINERY IN TATARSTAN, 1,000 KM FROM FRONT",
    "ZELENSKYY APPEALS FOR MORE AIR DEFENCES AFTER NEW STRIKES",
    "RUBIO WARNS NATO THE UKRAINE WAR COULD SPREAD FURTHER",
    "LE PEN: WOULD REVERSE FRANCE'S PALESTINE RECOGNITION IF ELECTED",
    "ISRAEL LAUNCHES OPERATION MILESTONE IN THE WEST BANK",
    "SYRIA NAVY CHIEF + 3 OFFICERS KILLED IN HOUTHI STRIKE IN SAUDI",
    "US ARMY REVIEW: KUWAIT DRONE ATTACK 'EVERY EFFORT' MADE",
    "NVIDIA CHIPS TRAINED IRAN-LINKED SATELLITE AI - CNBC DOCS",
    "US TREASURY CUTS OFF PAKISTANI LENDER UBL'S UAE BRANCHES",
    "NVIDIA'S HUANG TESTIFIES TO US SENATE OVER CHINA DEALINGS",
    "GOOGLE LAUNCHES GEMINI 4 LIVE, '3X FASTER' REAL-TIME AI",
    "SALESFORCE AI OUTLOOK DISAPPOINTS DESPITE AGENTFORCE GROWTH",
    "EU ORDERS META TO CURB AI-GENERATED SCAM ADS",
    "CANADA: AI CYBERATTACK 'UNDER CONTROL'; 4,600 HIT, 125,000 DOCS",
    "UK: AI TOOLS ENABLED CYBERATTACK ON PENSIONS DEPT, PM CONFIRMS",
    "UK GRID BOSS QUITS UNDER GOVERNMENT PRESSURE",
    "TRUMP ADMIN ORDERS PROBE OF AIR-TRAFFIC OUTAGE CONTRACTOR",
    "AFGHANS WHO AIDED US FACE DEPORTATION DESPITE SAFETY FEARS",
    "SUPREME COURT SPLIT OVER STATE AR-15 BANS",
    "INDIA BANK STRIKE OVER IDBI SALE TO CANADA'S FAIRFAX",
    "GAGAN NARANG IS NEW INDIAN OLYMPIC ASSOCIATION PRESIDENT",
]

TIMELINE = [
    "03:00 HOUTHI DEBRIS IN RIYADH",
    "08:00 KYIV MALL STRIKE",
    "09:00 NEPAL TOLL NOW 5,366",
    "10:00 EL NINO STRONGEST EVER",
    "11:00 MODI HAILS DELIMITATION",
    "11:48 BTC BELOW $53,000",
    "13:00 GAZA: 500 IN 60 DAYS",
    "14:30 KNIGHT RIDERS WIN",
    "15:05 BITCOIN DOWN 14%",
    "16:00 EISENKOT BACK ON TRACK",
]

NUMBERS = [
    ("$51,419", "BITCOIN, 2-YEAR LOW"),
    ("-12%", "BITCOIN IN ONE DAY"),
    ("$170BN", "CRYPTO VALUE WIPED"),
    ("5,366", "NEPAL FLOOD DEATH TOLL"),
    ("20,000", "GAZA TENTS FLOODED"),
    ("582", "RECORD T20 MATCH RUNS"),
]

LEFTOUT = ("SPOTIFY WRAPPED (2 DEC) • BUFFETT DIED 1 DEC, 96 • SENATE "
           "EPSTEIN BILL (2 DEC) • MLB LOCKOUT (2 DEC) • FORD RECALL "
           "704,152 (2 DEC) • NATO MISSILE SPLIT (2 DEC) • CANADA HACK "
           "DISCLOSED 1 DEC • AR-15 HEARING (2 DEC) • CHINA ORBITAL "
           "WEAPON (1 DEC) • SYRIA US AID PUBLISHED 2 DEC - ALL FIRST "
           "REPORTED BEFORE 3 DEC.")


# ------------------------------------------------------------- assembly

def build_page():
    sh = Sheet()
    masthead(sh)                          # 12..100
    y = lead_story(sh, 102)               # 102..254
    y = bar(sh, 258, "THE DAY IN TWELVE PICTURES",
            "1 LEAD + 12 CARDS + 26 BRIEFS = 39 STORIES")   # ..276
    col_w, gap, ch = 320, 8, 100
    for i, (kicker, head, deck, tag, art) in enumerate(CARDS):
        cx = 16 + (i % 3) * (col_w + gap)
        cy = 280 + (i // 3) * (ch + 4)
        card(sh, cx, cy, col_w, ch, kicker, head, deck, tag, art)
    y = briefs(sh, 696, BRIEFS)           # ..844
    y = timeline(sh, 848, TIMELINE)       # ..886
    y = numbers(sh, 890, NUMBERS)         # ..930
    y = leftout(sh, 934, reflow(LEFTOUT, 160))   # ..966
    footer(sh, 970)                       # sources, legend, rule at 1014
    return sh


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if not out_dir:
        out_dir = "/output" if os.path.isdir("/output") else "out"
    os.makedirs(out_dir, exist_ok=True)
    page = build_page()
    write_png(os.path.join(out_dir, "entry.png"), page.buf)
    print("wrote", os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
