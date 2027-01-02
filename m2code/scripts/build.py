"""Builds m2code: build.py [style ...], all four without arguments.

JetBrains Mono NL over BIZ UDGothic. A half-width character is exactly half as wide as a kanji.
The full-width letters and figures are drawn like the half-width ones, as tall and as thick as those of BIZ UD.
Of the other shapes of BIZ UD only "ー" is changed. In the italics only what comes from JetBrains leans.
"""

import os
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from math import atan, cos, degrees, hypot, radians, sin, tan

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.ttLib.tables.ttProgram import Program

sys.path.insert(0, "/work/scripts")
from match import matched
from outlines import bounds, swell
from soften import soften, tidy
from stems import stem

FAMILY, VERSION = "m2code", "1.0"
EM = 2048
K = EM / 1000
ROUNDING = 30 * K
STYLES = ["Regular", "Bold", "Italic", "BoldItalic"]

# How JetBrains Mono, 600 wide, gets into half a cell: its width and height, and what its upright strokes get back on each side.
CODE_WIDTH, CODE_HEIGHT, CODE_STROKE = 500 / 600, 0.96, {"Regular": 2, "Bold": 4}
# The upright strokes of JetBrains Mono.
SOURCE_STROKE = {"Regular": 90, "Bold": 125}
# In the full-width letters all slanted strokes are a little thinner than upright ones; the number is the height at which the first
# stroke is measured.
SLANTED, SLANTED_STROKE = {"A": 60, "V": 500, "W": 500, "X": 100, "v": 400, "w": 400, "x": 80, "y": 400}, 0.95

# Ascent and descent: for Windows and for macOS. The middle of both is the middle of a kanji, 380.
WINDOWS, MAC = (1104, 344), (980, 220)
MIDDLE = 380
# The middle of the lines in JetBrains Mono, and the height its blocks fill.
LINES_MIDDLE, BLOCKS = 370, (-300, 1020)
BOXES, BLOCK_CODES, POWERLINE = range(0x2500, 0x2580), range(0x2580, 0x25A0), range(0xE0B0, 0xE0B4)
# How far blocks reach into the next cell, so that no gap shows between them. The thinnest bars stay as they are.
BLOCK_REACH, BLOCKS_KEPT = 34, "▏▕"
# The dots of the shades: how many stand side by side in a cell, and how many rows of them in a line.
SHADES, SHADE_DOTS, SHADE_ROWS = "░▒▓", 5, 11

QUOTES = "‘’“”"
# Terminals give these one cell. JetBrains Mono lacks the corner; it is drawn with the lines of its sister └, as tall as in BIZ UD.
CHECK_MARK, CORNER = "✓", 0x23BF
CORNER_SHAPE = [(208, -120), (208, 880), (292, 880), (292, -36), (517, -36), (517, -120)]
# The full-width letters and figures: as tall as in BIZ UD, where they stand 25 lower, and with its strokes.
WIDE = [chr(c) for c in range(48, 123) if chr(c).isalnum()]
WIDE_SIZE, WIDE_BASE, WIDE_STROKE = 1.09, -25, {"Regular": 91, "Bold": 130}
# They go this part of the way to the width in BIZ UD, and become wider by no more than this.
WIDE_SHARE, WIDE_MOST = 0.5, 1.25
# Letters that are narrow by nature hardly become wider.
WIDE_NARROW = "1IJfijlrt"
# The middle of the zero, and how far its slash goes from there: across, up, and how thick it is.
ZERO_MIDDLE, ZERO_SLASH = 365, {"Regular": (150, 225, 58), "Bold": (150, 215, 70)}
# The long vowel mark "ー" begins with a short stroke from above, which tells it from the kanji "一": how high it rises and how wide it
# is, as parts of the thickness of the bar. In Bold it is smaller, as it would stand out there.
MARKS, MARK_HEAD = "ーｰ", {"Regular": (0.85, 0.95), "Bold": (0.65, 0.8)}
# Features of BIZ UD that lead to its own Latin letters are left out.
KEPT_FEATURES = ["ccmp", "vert", "vrt2", "jp78", "jp83", "jp90", "jp04", "trad", "nlck"]


def contours_of(font, glyphs, name):
    """The contours of a glyph, also of one put together from others."""
    glyph = font["glyf"][name]
    if glyph.isComposite():
        record, pen = DecomposingRecordingPen(glyphs), TTGlyphPen(None)
        glyphs[name].draw(record)
        record.replay(pen)
        glyph = pen.glyph()
    if glyph.numberOfContours < 1:
        return []
    points, ends, flags = glyph.coordinates, glyph.endPtsOfContours, glyph.flags
    starts = [0, *(end + 1 for end in ends[:-1])]
    return [[(points[i][0], points[i][1], bool(flags[i] & 1)) for i in range(a, b + 1)] for a, b in zip(starts, ends)]


def make_glyph(contours):
    glyph, points = Glyph(), [p for contour in contours for p in contour]
    glyph.numberOfContours = len(contours)
    if not contours:
        return glyph
    glyph.coordinates = GlyphCoordinates([(x, y) for x, y, _ in points])
    glyph.coordinates.toInt()
    glyph.flags = bytearray(int(on) for _, _, on in points)
    # The parts of a character overlap; this tells the renderer so.
    glyph.flags[0] |= 0x40
    glyph.endPtsOfContours = [sum(map(len, contours[: i + 1])) - 1 for i in range(len(contours))]
    glyph.program = Program()
    glyph.program.fromBytecode(b"")
    return glyph


def source(name):
    """A source font; the zero of the Latin ones is an oval with a slash instead of a dot, and the "ー" of BIZ UD has a head."""
    font = TTFont(f"/work/sources/{name}.ttf", recalcTimestamp=False)
    if not name.startswith("BIZ"):
        zero = font.getBestCmap()[48]
        font["glyf"][zero] = make_glyph(slashed(contours_of(font, font.getGlyphSet(), zero), ZERO_SLASH["Bold" if "-Bold" in name else "Regular"], tan(radians(-font["post"].italicAngle))))
        font["glyf"][zero].recalcBounds(font["glyf"])
    else:
        head_marks(font, "Bold" if name.endswith("Bold") else "Regular")
    return font


def vertical_forms(font, name):
    """What a glyph becomes in vertical text."""
    table, found = font["GSUB"].table, set()
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag in ("vert", "vrt2"):
            for i in record.Feature.LookupListIndex:
                found |= {getattr(getattr(sub, "ExtSubTable", sub), "mapping", {}).get(name) for sub in table.LookupList.Lookup[i].SubTable}
    return found - {None}


def head_marks(font, weight):
    """Gives the long vowel marks of BIZ UD their head. The bar itself and the width stay; in vertical text the head is at the top.

    There it points left in "ー", as "～" is mirrored, too. The half-width kana lie on their side, so in "ｰ" it points right."""
    glyf, hmtx, vmtx = font["glyf"], font["hmtx"], font["vmtx"]
    rise, wide = MARK_HEAD[weight]
    for c in MARKS:
        name = font.getBestCmap()[ord(c)]
        for one, down in [(name, False), *((form, True) for form in sorted(vertical_forms(font, name)))]:
            old = glyf[one]
            left, bottom, right, top = old.xMin, old.yMin, old.xMax, old.yMax
            long, thick = (top - bottom, right - left) if down else (right - left, top - bottom)
            # Along the bar from its beginning, and up from its lower side.
            shape = [(0, 1 + rise), (wide, 1 + rise), (wide + 0.5, 1), (long / thick, 1), (long / thick, 0), (0.5, 0)]
            if not down:
                points = [(left + u * thick, bottom + v * thick, True) for u, v in shape]
            elif c == "ｰ":
                points = [(left + v * thick, top - u * thick, True) for u, v in shape]
            else:
                points = [(right - v * thick, top - u * thick, True) for u, v in reversed(shape)]
            glyf[one] = new = make_glyph([points])
            new.recalcBounds(glyf)
            hmtx[one] = hmtx[one][0], new.xMin
            vmtx[one] = vmtx[one][0], vmtx[one][1] + top - new.yMax


def oval(a, b, clockwise):
    """An ellipse around the middle, a across and b up, as twelve curves."""
    points = []
    for step in range(12):
        t, far = radians(30 * step), 1 / cos(radians(15))
        points += [(a * cos(t), b * sin(t), True), (a * far * cos(t + radians(15)), b * far * sin(t + radians(15)), False)]
    return points[:1] + points[:0:-1] if clockwise else points


def slashed(contours, slash, slope):
    """The zero as an oval, which tells it from the O, with a slash that ends inside the stroke around it."""
    outer, left, right, end = crossings(contours[:2], ZERO_MIDDLE)
    x, y, stroke = slash
    a, b = y / hypot(x, y) * stroke / 2, x / hypot(x, y) * stroke / 2
    slash = [(-x + a, -y - b, True), (-x - a, -y + b, True), (x - a, y + b, True), (x + a, y - b, True)]
    tall = [(max(y for _, y, _ in c) - min(y for _, y, _ in c)) / 2 for c in contours[:2]]
    shapes = [oval((end - outer) / 2, tall[0], True), oval((right - left) / 2, tall[1], False), slash]
    return [[((left + right) / 2 + u + slope * v, ZERO_MIDDLE + v, on) for u, v, on in shape] for shape in shapes]


def half_width(code, base_width):
    """Whether this character is taken from JetBrains Mono; base_width is its width in BIZ UDGothic, None where it has none."""
    c, kind = chr(code), unicodedata.category(chr(code))
    if kind[0] == "M" or kind == "Cf" and code != 0xAD:
        return False
    return base_width in (None, 500) or kind[0] == "L" and code < 0x2000 or code in BOXES or code in BLOCK_CODES or c in QUOTES + CHECK_MARK


def shade(c):
    """One of ░▒▓: dots, a chessboard, or a net."""
    wide = 500 / SHADE_DOTS / 2
    # The first and the last row are half as tall: the shades end level with "█", and two lines of them join without a seam.
    high = (WINDOWS[0] + WINDOWS[1]) / SHADE_ROWS / 2
    edges = [-WINDOWS[1], *(-WINDOWS[1] + high * (i + 0.5) for i in range(2 * SHADE_ROWS)), WINDOWS[0]]
    rows = list(zip(edges, edges[1:]))
    box = lambda left, low, right, top: [(x * K, y * K, True) for x, y in ((left, low), (left, top), (right, top), (right, low))]
    dots = lambda rows, first: [box(wide * i, low, wide * (i + 1), top) for low, top in rows for i in range(first, 2 * SHADE_DOTS, 2)]
    if c == "▓":
        return [box(-BLOCK_REACH, low, 500 + BLOCK_REACH, top) for low, top in rows[::2]] + dots([(edges[0], edges[-1])], 1)
    return dots(rows[::2], 1) + (dots(rows[1::2], 0) if c == "▒" else [])


def half_shape(code, contours, weight):
    if chr(code) in SHADES:
        return shade(chr(code))
    low, high = BLOCKS
    x = lambda v: v * CODE_WIDTH
    if code in BLOCK_CODES or code in POWERLINE:
        # As tall as the line.
        up = (sum(WINDOWS)) / (high - low)
        contours = [[(x(a), (MIDDLE + (b / K - (low + high) / 2) * up) * K, on) for a, b, on in contour] for contour in contours]
        if code in BLOCK_CODES and chr(code) not in BLOCKS_KEPT:
            reach = lambda a: -BLOCK_REACH * K if a < K else (500 + BLOCK_REACH) * K if a > 499 * K else a
            contours = [[(reach(a), b, on) for a, b, on in contour] for contour in contours]
        return contours
    if code in BOXES:
        # Strokes across become as thick as upright ones. The corners stay sharp, so that lines connect.
        return swell([[(x(a), b + (MIDDLE - LINES_MIDDLE) * K, on) for a, b, on in contour] for contour in contours], 0, -8 * K)
    contours = [[(x(a), b * CODE_HEIGHT, on) for a, b, on in contour] for contour in contours]
    return rounded(swell(contours, CODE_STROKE[weight] * K, 0))


def rounded(contours):
    return tidy(soften([c for c in contours if len(c) > 2], ROUNDING))


def between(light, bold, across, up):
    """A glyph between the two weights, or a little beyond: 0 is Regular, 1 is Bold. Its widths and heights have a weight each.

    Both have the same points, see match.py, so the strokes change as their designer meant, and the joints stay clean."""
    return [[(a[0] + (b[0] - a[0]) * across, a[1] + (b[1] - a[1]) * up, a[2]) for a, b in zip(p, q)] for p, q in zip(light, bold)]


def weight_for(stroke, strokes=SOURCE_STROKE):
    return (stroke - strokes["Regular"]) / (strokes["Bold"] - strokes["Regular"])


def slanted_stroke(contours, height):
    """The thickness of the first stroke at this height, across the stroke."""
    (a, b), (c, d) = (crossings(contours, y * K)[:2] for y in (height, height + 30))
    return (b - a) / K / hypot(1, (c + d - a - b) / 2 / (30 * K))


def strokes_of(light, bold, c):
    """The upright strokes of a letter in both weights; the three of "m" are thinner than others."""
    return {"Regular": stem(light, c), "Bold": stem(bold, c)} if c == "m" else SOURCE_STROKE


def fit(c, shapes, strokes, want, target, rise=1):
    """The scale and the weight across that together give a letter this width and the right strokes."""
    def scaled(w):
        xs = [x / K for contour in between(*shapes, w, 0) for x, _, _ in contour]
        return want / (max(xs) - min(xs))

    if c in SLANTED:
        thin, thick = -1.5, 2
        for _ in range(30):
            w = (thin + thick) / 2
            scale = scaled(w)
            contours = [[(x * scale, y * rise, on) for x, y, on in contour] for contour in between(*shapes, w, 0)]
            thin, thick = (w, thick) if slanted_stroke(contours, SLANTED[c] * rise) < target * SLANTED_STROKE else (thin, w)
        return scale, w
    scale = 1
    for _ in range(30):
        w = min(1.8, max(-0.8, weight_for(target / scale, strokes)))
        scale = scaled(w)
    return scale, w


def crossings(contours, at, axis=0):
    """Where the outline meets the line y = at, or x = at for the other axis, in order."""
    found = []
    for contour in contours:
        for a, b in zip(contour, contour[1:] + contour[:1]):
            u, v = a[1 - axis], b[1 - axis]
            if (u < at) != (v < at):
                found.append(a[axis] + (b[axis] - a[axis]) * (at - u) / (v - u))
    return sorted(found)


def wide_letters(base, light, bold, weight):
    """The full-width letters and figures: {character: contours}."""
    target, result = WIDE_STROKE[weight], {}
    for c in WIDE:
        shapes = matched(*(contours_of(f, f.getGlyphSet(), f.getBestCmap()[ord(c)]) for f in (light, bold)))
        own, model = bounds(shapes[weight == "Bold"]), bounds(contours_of(base, base.getGlyphSet(), base.getBestCmap()[ord(c) + 0xFEE0]))
        ink = (own[2] - own[0]) / K * WIDE_SIZE
        wider = max(1, (model[2] - model[0]) / K / ink) ** WIDE_SHARE
        scale, w = fit(c, shapes, strokes_of(light, bold, c), ink * min(wider, 1.1 if c in WIDE_NARROW else WIDE_MOST), target, WIDE_SIZE)
        contours = between(*shapes, w, weight_for(target / WIDE_SIZE))
        low, _, high, _ = bounds(contours)
        result[c] = rounded([[((x - (low + high) / 2) * scale + EM / 2, (y / K * WIDE_SIZE + WIDE_BASE) * K, on) for x, y, on in contour] for contour in contours])
    return result


def rename(font, style):
    notice = open("/work/OFL.txt", encoding="utf8").read().split("\n\n")[0]
    spaced = style.replace("BoldItalic", "Bold Italic")
    full = f"{FAMILY} {spaced}"
    font["name"] = table = newTable("name")
    table.names = []
    for number, text in {
        0: " ".join(notice.split("\n")), 1: FAMILY, 2: spaced, 3: f"{VERSION};{FAMILY}-{style}", 4: FAMILY if style == "Regular" else full, 5: f"Version {VERSION}",
        6: f"{FAMILY}-{style}", 8: "menimani", 9: "menimani", 10: "JetBrains Mono NL over BIZ UDGothic.",
        11: "https://github.com/menimani/fonts",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }.items():
        table.setName(text, number, 3, 1, 0x409)


def build(style):
    weight, italic = "Bold" if style.startswith("Bold") else "Regular", style.endswith("Italic")
    font = source(f"BIZUDGothic-{weight}")
    latin = source(f"JetBrainsMonoNL-{style}")
    cmap, hmtx, glyf = dict(font.getBestCmap()), font["hmtx"], font["glyf"]
    base_width = lambda c: round(hmtx[cmap[c]][0] / K) if c in cmap else None
    take = [c for c in latin.getBestCmap() if half_width(c, base_width(c))]

    options = Options()
    options.layout_features, options.hinting = [], False
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=take)
    subsetter.subset(latin)
    scale_upem(latin, EM)

    height = font["vmtx"][cmap[0x3042]][0]
    origin = glyf[cmap[0x3042]].yMax + font["vmtx"][cmap[0x3042]][1]
    order = font.getGlyphOrder()

    def add(name, glyph, advance):
        order.append(name)
        glyf.glyphs[name] = glyph
        if glyph.numberOfContours:
            glyph.recalcBounds(glyf)
        hmtx[name] = (advance, getattr(glyph, "xMin", 0) if glyph.numberOfContours else 0)
        font["vmtx"][name] = (height, origin - glyph.yMax if glyph.numberOfContours else 0)

    names, shapes = {}, latin.getGlyphSet()
    for c in take:
        old = latin.getBestCmap()[c]
        if old not in names:
            names[old] = f"jet{c:04X}"
            contours = contours_of(latin, shapes, old)
            add(names[old], make_glyph(half_shape(c, contours, weight) if contours else []), EM // 2)
        cmap[c] = names[old]
    add("corner", make_glyph([[(x * K, y * K, True) for x, y in CORNER_SHAPE]]), EM // 2)
    cmap[CORNER] = "corner"
    wide, *uprights = [source(f"BIZUDGothic-{weight}")] + [source(f"JetBrainsMonoNL-{name}") for name in ("Regular", "Bold")]
    for one in uprights:
        scale_upem(one, EM)
    letters = wide_letters(wide, *uprights, weight)
    # The full-width signs stay those of the base, with its widths and its forms for vertical text.
    for letter, contours in letters.items():
        c = ord(letter) + 0xFEE0
        add(f"full{c:04X}", make_glyph(contours), EM)
        cmap[c] = f"full{c:04X}"
    font.setGlyphOrder(order)
    glyf.glyphOrder = order

    for table in font["cmap"].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap = {**table.cmap, **{c: n for c, n in cmap.items() if table.format == 12 or c < 0x10000}}
    font["cmap"].tables = [t for t in font["cmap"].tables if t.isUnicode()]
    for tag in ("DSIG", "meta", "hdmx", "VDMX", "LTSH"):
        if tag in font:
            del font[tag]
    options = Options()
    options.layout_features, options.hinting, options.notdef_outline, options.glyph_names = KEPT_FEATURES, True, True, True
    options.layout_scripts, options.name_IDs = ["*"], ["*"]
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=cmap.keys())
    subsetter.subset(font)

    rename(font, style)
    os2, hhea, head = font["OS/2"], font["hhea"], font["head"]
    glyf, cmap = font["glyf"], font.getBestCmap()
    (up, down), (mac_up, mac_down) = WINDOWS, MAC
    os2.usWinAscent, os2.usWinDescent, os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = round(up * K), round(down * K), round(880 * K), -round(120 * K), 0
    hhea.ascent, hhea.descent, hhea.lineGap = round(mac_up * K), -round(mac_down * K), 0
    os2.sxHeight, os2.sCapHeight, os2.achVendID = glyf[cmap[ord("x")]].yMax, glyf[cmap[ord("H")]].yMax, "MNMN"
    os2.usWeightClass = 700 if weight == "Bold" else 400
    os2.fsSelection = os2.fsSelection & ~0b1100001 | ((weight == "Bold") << 5 | italic or 1 << 6)
    head.macStyle = (weight == "Bold") | italic << 1
    os2.recalcUnicodeRanges(font)
    os2.recalcAvgCharWidth(font)
    # Editors take the width of a column from here.
    os2.xAvgCharWidth = EM // 2
    os2.panose.bFamilyType, os2.panose.bProportion, font["post"].isFixedPitch = 2, 9, 1
    if italic:
        slope = tan(radians(9)) * (CODE_WIDTH / CODE_HEIGHT)
        font["post"].italicAngle = -round(degrees(atan(slope)), 1)
        hhea.caretSlopeRise, hhea.caretSlopeRun = 1000, round(slope * 1000)
    font.save(f"/work/build/{FAMILY}-{style}.ttf")
    return f"{FAMILY}-{style}: {len(font.getGlyphOrder())} glyphs, {len(cmap)} characters, {len(take)} from JetBrains"


if __name__ == "__main__":
    styles = sys.argv[1:] or STYLES
    os.makedirs("/work/build", exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, styles):
            print(line)
