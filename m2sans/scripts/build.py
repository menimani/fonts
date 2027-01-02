"""Builds m2sans: build.py [style ...], all four without arguments.

JetFlex Sans, the proportional JetBrains Mono, over BIZ UDPGothic. Its letters are as wide as those of Noto Sans JP and as thick
as the kanji. The full-width letters and figures are drawn like the half-width ones, as tall and as thick as those of BIZ UD, and
keep their cell. Of the other shapes of BIZ UD only "ー" is changed. In the italics only what comes from JetFlex Sans leans.
"""

import json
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
from outlines import bounds
from soften import soften, tidy
from stems import stem

FAMILY, VERSION = "m2sans", "0.101"
EM = 2048
K = EM / 1000
ROUNDING = 30 * K
STYLES = ["Regular", "Bold", "Italic", "BoldItalic"]

# The upright strokes of JetFlex Sans, and what they become: those of the kanji are 83 and 115.
JETFLEX_STROKE, SANS_STROKE = {"Regular": 90, "Bold": 125}, {"Regular": 84, "Bold": 117}
# A letter takes the width of Noto Sans JP if that changes it by no more than this. These would come too close to their neighbours.
SANS_FIT, SANS_OWN_WIDTH = (0.8, 1.25), "fjrY"
SANS_SPACE = 260
# Slanted strokes differ in JetFlex Sans, from 72 in "X" to 102 in "W". Here all are a little thinner than upright ones; the number
# is the height at which the first stroke is measured.
SLANTED, SLANTED_STROKE = {"A": 60, "V": 500, "W": 500, "X": 100, "v": 400, "w": 400, "x": 80, "y": 400}, 0.95
# The side bearings of "@", before the spacing of pairs; its own, 188, stand out in an address.
AT_SIDES = 140

# Ascent and descent: for Windows and for macOS. The middle of both is the middle of a kanji, 380.
WINDOWS, MAC = (1104, 344), (980, 220)
MIDDLE = 380
# Signs that Japanese text writes as wide as a kanji stay those of BIZ UD.
JAPANESE_SIGNS = "§¶±×÷†‡—…′″←↑→↓⇒⇔√∞≠‐"
# The full-width letters and figures: as tall as in BIZ UD, where they stand 25 lower, and with its strokes.
WIDE = [chr(c) for c in range(48, 123) if chr(c).isalnum()]
WIDE_SIZE, WIDE_BASE, WIDE_STROKE = 1.09, -25, {"Regular": 91, "Bold": 130}
# They go this part of the way to the width in BIZ UD, and become wider by no more than this.
WIDE_SHARE, WIDE_MOST = 0.5, 1.25
# Letters that are narrow by nature hardly become wider.
WIDE_NARROW = "1IJfijlrt"
# These end like the "l": a foot at the left would touch the letter before, as in "li".
DOTTED = "iìíîïı"
# The middle of the zero, and how far its slash goes from there: across, up, and how thick it is.
ZERO_MIDDLE, ZERO_SLASH = 365, {"Regular": (150, 225, 58), "Bold": (150, 215, 70)}
# The slash is thinner by this much, so that dates and amounts stay calm.
SANS_SLASH = 0.86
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
    """A source font; the zero of the Latin ones is an oval with a slash instead of a dot, and their "i" has no foot at the left. The "ー" of BIZ UD has a head."""
    font = TTFont(f"/work/sources/{name}.ttf", recalcTimestamp=False)
    if not name.startswith("BIZ"):
        zero = font.getBestCmap()[48]
        font["glyf"][zero] = make_glyph(slashed(contours_of(font, font.getGlyphSet(), zero), ZERO_SLASH["Bold" if "-Bold" in name else "Regular"], SANS_SLASH, tan(radians(-font["post"].italicAngle))))
        font["glyf"][zero].recalcBounds(font["glyf"])
        end_like_l(font, tan(radians(-font["post"].italicAngle)))
    else:
        head_marks(font, "Bold" if name.endswith("Bold") else "Regular")
    return font


def end_like_l(font, slope):
    """Gives every "i" the body of a short "l", with the room around it that the "l" has. What is above it moves along."""
    cmap, glyphs, hmtx = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    (tall,), plain = contours_of(font, glyphs, cmap[ord("l")]), hmtx[cmap[ord("i")]][0]
    top, lower = max(y for _, y, _ in tall), max(y for _, y, _ in contours_of(font, glyphs, cmap[ord("ı")])[0])
    short = [(x - slope * (top - lower), y - (top - lower), on) if y > top / 2 else (x, y, on) for x, y, on in tall]
    made = {}
    for c in DOTTED:
        body, *above = contours_of(font, glyphs, cmap[ord(c)])
        advance = hmtx[cmap[ord(c)]][0]
        # An accent makes the letter wider, by as much at both sides.
        placed = [(x + (advance - plain) / 2, y, on) for x, y, on in short]
        moved = crossings([placed], lower / 2)[0] - crossings([body], lower / 2)[0]
        made[cmap[ord(c)]] = [placed, *([(x + moved, y, on) for x, y, on in contour] for contour in above)], advance + hmtx[cmap[ord("l")]][0] - plain
    for name, (contours, advance) in made.items():
        font["glyf"][name] = make_glyph(contours)
        font["glyf"][name].recalcBounds(font["glyf"])
        hmtx[name] = advance, font["glyf"][name].xMin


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


def slashed(contours, slash, thickness, slope):
    """The zero as an oval, which tells it from the O, with a slash that ends inside the stroke around it."""
    outer, left, right, end = crossings(contours[:2], ZERO_MIDDLE)
    x, y, stroke = slash
    stroke *= thickness
    a, b = y / hypot(x, y) * stroke / 2, x / hypot(x, y) * stroke / 2
    slash = [(-x + a, -y - b, True), (-x - a, -y + b, True), (x - a, y + b, True), (x + a, y - b, True)]
    tall = [(max(y for _, y, _ in c) - min(y for _, y, _ in c)) / 2 for c in contours[:2]]
    shapes = [oval((end - outer) / 2, tall[0], True), oval((right - left) / 2, tall[1], False), slash]
    return [[((left + right) / 2 + u + slope * v, ZERO_MIDDLE + v, on) for u, v, on in shape] for shape in shapes]


def proportional(code, base_width):
    """Whether this character is taken from JetFlex Sans; base_width is its width in BIZ UDPGothic, None where it has none."""
    return unicodedata.category(chr(code))[0] != "M" and (base_width is None or chr(code) not in JAPANESE_SIGNS)


def rounded(contours):
    return tidy(soften([c for c in contours if len(c) > 2], ROUNDING))


def between(light, bold, across, up):
    """A glyph between the two weights, or a little beyond: 0 is Regular, 1 is Bold. Its widths and heights have a weight each.

    JetFlex Sans has the same points in both, so the strokes change as its designer meant, and the joints stay clean."""
    return [[(a[0] + (b[0] - a[0]) * across, a[1] + (b[1] - a[1]) * up, a[2]) for a, b in zip(p, q)] for p, q in zip(light, bold)]


def weight_for(stroke, strokes=JETFLEX_STROKE):
    return (stroke - strokes["Regular"]) / (strokes["Bold"] - strokes["Regular"])


def slanted_stroke(contours, height):
    """The thickness of the first stroke at this height, across the stroke."""
    (a, b), (c, d) = (crossings(contours, y * K)[:2] for y in (height, height + 30))
    return (b - a) / K / hypot(1, (c + d - a - b) / 2 / (30 * K))


def strokes_of(light, bold, c):
    """The upright strokes of a letter in both weights; the three of "m" are thinner than others."""
    return {"Regular": stem(light, c), "Bold": stem(bold, c)} if c == "m" else JETFLEX_STROKE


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


def plan_widths(light, bold, weight, italic=False):
    """How each character of JetFlex Sans gets its width: {character: (scale, advance, shift, weight across)}, per 1000."""
    all_widths = json.load(open("/work/design/widths.json", encoding="utf8"))
    cmap, plan = light.getBestCmap(), {}
    for code, name in cmap.items():
        c = chr(code)
        shapes = [contours_of(f, f.getGlyphSet(), f.getBestCmap()[code]) for f in (light, bold)]
        if not shapes[0]:
            continue
        strokes = strokes_of(light, bold, c)
        advances = [f["hmtx"][f.getBestCmap()[code]][0] / K for f in (light, bold)]

        def box(w):
            xs = [x / K for contour in between(*shapes, w, 0) for x, _, _ in contour]
            return min(xs), max(xs), advances[0] + (advances[1] - advances[0]) * w

        low, high, old = box(float(weight == "Bold"))
        target, narrow = SANS_STROKE[weight], high - low <= 150
        # As wide as before, with the new stroke.
        scale, w = (1, weight_for(target)) if narrow else fit(c, shapes, strokes, high - low, target)
        advance, middle = old, (low + high - old) / 2
        if c in all_widths[weight] and c not in SANS_OWN_WIDTH:
            new, left, right = all_widths[weight][c]
            # Both weights follow Noto Sans JP, or neither.
            scales = [] if narrow else [fit(c, shapes, strokes, all_widths[s][c][2] - all_widths[s][c][1], SANS_STROKE[s])[0] for s in all_widths]
            if scales and SANS_FIT[0] <= min(scales) and max(scales) <= SANS_FIT[1]:
                (scale, w), advance, middle = fit(c, shapes, strokes, right - left, target), new, (left + right - new) / 2
            if c.isdigit():
                advance, middle = new, 0
        if c == "@":
            advance, middle = high - low + 2 * AT_SIDES, 0
        low, high, old = box(w)
        plan[c] = scale, advance, middle - (low + high - old) / 2 * scale, w
    if italic:
        # The italic "y" is a "u" with a tail.
        plan["y"] = plan["u"]
    for code in cmap:
        # A letter with an accent goes with the letter.
        base = unicodedata.normalize("NFD", chr(code))[0]
        if base != chr(code) and base.isalpha() and base in plan:
            plan[chr(code)] = plan[base]
    return plan


def sans_shape(shapes, advances, plan, weight, slope):
    scale, advance, shift, w = plan
    old = advances[0] + (advances[1] - advances[0]) * w
    # An italic is scaled standing upright.
    upright = [[[(x - slope * y, y, on) for x, y, on in contour] for contour in contours] for contours in shapes]
    contours = between(*upright, w, weight_for(SANS_STROKE[weight]))
    return rounded([[((x - old / 2) * scale + (advance / 2 + shift) * K + slope * y, y, on) for x, y, on in contour] for contour in contours]), round(advance * K)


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
        shapes = [contours_of(f, f.getGlyphSet(), f.getBestCmap()[ord(c)]) for f in (light, bold)]
        own, model = bounds(shapes[weight == "Bold"]), bounds(contours_of(base, base.getGlyphSet(), base.getBestCmap()[ord(c) + 0xFEE0]))
        ink = (own[2] - own[0]) / K * WIDE_SIZE
        wider = max(1, (model[2] - model[0]) / K / ink) ** WIDE_SHARE
        scale, w = fit(c, shapes, strokes_of(light, bold, c), ink * min(wider, 1.1 if c in WIDE_NARROW else WIDE_MOST), target, WIDE_SIZE)
        contours = between(*shapes, w, weight_for(target / WIDE_SIZE))
        low, _, high, _ = bounds(contours)
        result[c] = rounded([[((x - (low + high) / 2) * scale + EM / 2, (y / K * WIDE_SIZE + WIDE_BASE) * K, on) for x, y, on in contour] for contour in contours])
    return result


def add_kerning(font, latin, names):
    """The spacing of pairs of JetFlex Sans, for the glyphs taken from it."""
    table = latin["GPOS"]
    for lookup in table.table.LookupList.Lookup:
        for sub in (getattr(one, "ExtSubTable", one) for one in lookup.SubTable):
            sub.Coverage.glyphs = [names[n] for n in sub.Coverage.glyphs]
            if sub.Format == 1:
                # The pairs follow the order of the glyphs, which is a new one.
                both = sorted(zip(sub.Coverage.glyphs, sub.PairSet), key=lambda one: font.getGlyphID(one[0]))
                sub.Coverage.glyphs, sub.PairSet = [g for g, _ in both], [p for _, p in both]
                for pairs in sub.PairSet:
                    for record in pairs.PairValueRecord:
                        record.SecondGlyph = names[record.SecondGlyph]
                    pairs.PairValueRecord.sort(key=lambda record: font.getGlyphID(record.SecondGlyph))
            else:
                sub.Coverage.glyphs.sort(key=font.getGlyphID)
                for classes in (sub.ClassDef1, sub.ClassDef2):
                    classes.classDefs = {names[n]: number for n, number in classes.classDefs.items()}
    font["GPOS"] = table


def rename(font, style):
    notice = open("/work/OFL.txt", encoding="utf8").read().split("\n\n")[0]
    spaced = style.replace("BoldItalic", "Bold Italic")
    full = f"{FAMILY} {spaced}"
    font["name"] = table = newTable("name")
    table.names = []
    for number, text in {
        0: " ".join(notice.split("\n")), 1: FAMILY, 2: spaced, 3: f"{VERSION};{FAMILY}-{style}", 4: FAMILY if style == "Regular" else full, 5: f"Version {VERSION}",
        6: f"{FAMILY}-{style}", 8: "menimani", 9: "menimani", 10: "JetFlex Sans over BIZ UDPGothic.",
        11: "https://github.com/menimani/fonts",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }.items():
        table.setName(text, number, 3, 1, 0x409)


def build(style):
    weight, italic = "Bold" if style.startswith("Bold") else "Regular", style.endswith("Italic")
    font = source(f"BIZUDPGothic-{weight}")
    latin = source(f"JetFlexSans-{style}")
    cmap, hmtx, glyf = dict(font.getBestCmap()), font["hmtx"], font["glyf"]
    base_width = lambda c: round(hmtx[cmap[c]][0] / K) if c in cmap else None
    take = [c for c in latin.getBestCmap() if proportional(c, base_width(c))]

    options = Options()
    options.layout_features, options.hinting = ["kern"], False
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

    weights = [source(f"JetFlexSans-{name}") for name in (["Italic", "BoldItalic"] if italic else ["Regular", "Bold"])]
    uprights = [source(f"JetFlexSans-{name}") for name in ("Regular", "Bold")]
    for one in weights + uprights:
        scale_upem(one, EM)
    plan, slope = plan_widths(*uprights, weight, italic), tan(radians(-latin["post"].italicAngle))
    names, shapes = {}, latin.getGlyphSet()
    for c in take:
        old = latin.getBestCmap()[c]
        if old not in names:
            names[old] = f"jet{c:04X}"
            contours = contours_of(latin, shapes, old)
            contours, advance = sans_shape([contours_of(f, f.getGlyphSet(), f.getBestCmap()[c]) for f in weights], [f["hmtx"][f.getBestCmap()[c]][0] for f in weights], plan[chr(c)], weight, slope) if contours else ([], round(SANS_SPACE * K))
            add(names[old], make_glyph(contours), advance)
        cmap[c] = names[old]
    letters = wide_letters(source(f"BIZUDGothic-{weight}"), *uprights, weight)
    # The full-width signs stay those of the base, with its widths and its forms for vertical text.
    for letter, contours in letters.items():
        c = ord(letter) + 0xFEE0
        add(f"full{c:04X}", make_glyph(contours), EM)
        cmap[c] = f"full{c:04X}"
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    # Glyphs of the source that no character leads to have no new name.
    for lookup in latin["GPOS"].table.LookupList.Lookup:
        for sub in (getattr(one, "ExtSubTable", one) for one in lookup.SubTable):
            for name in [*sub.Coverage.glyphs, *([*sub.ClassDef1.classDefs, *sub.ClassDef2.classDefs] if sub.Format == 2 else [r.SecondGlyph for p in sub.PairSet for r in p.PairValueRecord])]:
                if name not in names:
                    raise SystemExit(f"{FAMILY}-{style}: pair with the unknown glyph {name}")
    add_kerning(font, latin, names)

    for table in font["cmap"].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap = {**table.cmap, **{c: n for c, n in cmap.items() if table.format == 12 or c < 0x10000}}
    font["cmap"].tables = [t for t in font["cmap"].tables if t.isUnicode()]
    for tag in ("DSIG", "meta", "hdmx", "VDMX", "LTSH"):
        if tag in font:
            del font[tag]
    options = Options()
    options.layout_features, options.hinting, options.notdef_outline, options.glyph_names = [*KEPT_FEATURES, "kern"], True, True, True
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
    os2.panose.bFamilyType, os2.panose.bProportion, font["post"].isFixedPitch = 2, 0, 0
    if italic:
        slope = tan(radians(9))
        font["post"].italicAngle = -round(degrees(atan(slope)), 1)
        hhea.caretSlopeRise, hhea.caretSlopeRun = 1000, round(slope * 1000)
    font.save(f"/work/build/{FAMILY}-{style}.ttf")
    return f"{FAMILY}-{style}: {len(font.getGlyphOrder())} glyphs, {len(cmap)} characters, {len(take)} from JetFlex Sans"


if __name__ == "__main__":
    styles = sys.argv[1:] or STYLES
    os.makedirs("/work/build", exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, styles):
            print(line)
