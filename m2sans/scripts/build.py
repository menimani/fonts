"""Builds m2sans: build.py [style ...], all four without arguments.

It starts as the font of cells.py, JetBrains Mono NL over BIZ UDGothic. The half-width letters are drawn anew for text, signs lose
the room of a cell, and pairs of characters are spaced. Figures, full-width characters and Japanese stay as they are there.
"""

import os
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from math import radians, tan

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable

sys.path.insert(0, "/work/scripts")
from cells import EM, K, STYLES, cells, contours_of, make_glyph, rounded
from letters import AFTER_I, LETTERS, ROUND, ROUND_AT_LEFT, ROUND_AT_RIGHT, WEIGHTS, WIDER, letter, placed
from marks import composed
from outlines import bounds
from soften import flat

FAMILY, VERSION = "m2sans", "1.0"

# The height of letters against JetBrains Mono, as in the cells, their upright strokes, and the width of the space.
TALL, STROKE, SPACE = 0.96, {"Regular": 82, "Bold": 114}, 310
# Greek and Cyrillic letters, which have no width of their own in letters.py: capitals and small ones.
WIDER_OTHERS = 1.08, 0.95
# The room at the left and right of signs; their shapes are those of the cells.
SIGNS = {
    **dict.fromkeys(".,:;·…", (72, 72)), **dict.fromkeys("!¡", (80, 80)), **dict.fromkeys("?¿", (45, 45)),
    **dict.fromkeys("'\"", (62, 62)), **dict.fromkeys("‘’“”", (48, 48)), "`": (60, 60),
    "(": (70, 32), ")": (32, 70), "[": (80, 34), "]": (34, 80), "{": (36, 32), "}": (32, 36),
    "/": (22, 22), "\\": (22, 22), "-": (52, 52), "_": (20, 20), "@": (48, 48),
}
# Signs of BIZ UDGothic that stand in text without the room of a full cell, as in "25°C".
TRIMMED = {"°": (34, 52), "\u2010": (73, 73)}
# The long dash is the full-width line of BIZ UDGothic, so that two of them join.
DASH, LINE = "—", "―"
# With the mark at their right these keep their distance from the next letter.
BESIDE = "ďľĽť"

# What a slanted letter at the end and at the start of a word keeps free beside an upright neighbour, and the most that it gets for it.
OUTSIDE = {"end": (85, 110), "start": (65, 60)}
STEM_AT_LEFT, STEM_AT_RIGHT = "bhiklmnpru", "adghijmnqu"
# The pairs: where a letter is measured, in so many steps between these heights.
STEPS, LOW, HIGH = 60, -180, 740
HEIGHTS = [LOW + (i + 0.5) * (HIGH - LOW) / STEPS for i in range(STEPS)]
# Letters without pairs of their own, and the signs that have some.
UNPAIRED, PAIRED_SIGNS = "ıµæÆœŒðþÞßÐØø", [".", ",", "’", "”", "-", ")", *"([{"]
# What a bracket keeps free beside an arm, as in "f)", and beside the hook of the "j", as in "(j".
BRACKET = 56


def rename(font, style):
    notice = open("/work/OFL.txt", encoding="utf8").read().split("\n\n")[0]
    spaced = style.replace("BoldItalic", "Bold Italic")
    full = f"{FAMILY} {spaced}"
    font["name"] = table = newTable("name")
    table.names = []
    for number, text in {
        0: " ".join(notice.split("\n")), 1: FAMILY, 2: spaced, 3: f"{VERSION};{FAMILY}-{style}", 4: FAMILY if style == "Regular" else full, 5: f"Version {VERSION}",
        6: f"{FAMILY}-{style}", 8: "menimani", 9: "menimani", 10: "JetBrains Mono NL, drawn for text, over BIZ UDGothic.",
        11: "https://github.com/menimani/fonts",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }.items():
        table.setName(text, number, 3, 1, 0x409)


def draw_letters(font, monos, weight):
    """All letters that are half a cell wide: {letter: (contours, advance)}, upright and as tall as in JetBrains Mono, and for those with
    marks the letter that they are spaced like."""
    cmap, hmtx, sets = font.getBestCmap(), font["hmtx"], {w: f.getGlyphSet() for w, f in monos.items()}
    raws = {w: (lambda c, w=w: contours_of(monos[w], sets[w], monos[w].getBestCmap()[ord(c)])) for w in WEIGHTS}
    in_mono = set(monos["Regular"].getBestCmap()) & set(monos["Bold"].getBestCmap())
    made = {c: letter(c, weight, raws, WIDER.get(c, 1), STROKE[weight]) for c in LETTERS}

    # What composed() needs beside the letters.
    parts = dict(made)
    for c in "·’":
        shape = [[(x * K, y * K, on) for x, y, on in contour] for contour in raws[weight](c)]
        low, _, high, _ = bounds(shape)
        parts[c] = [[(x - low + 60 * K, y, on) for x, y, on in contour] for contour in shape], round(high - low + 120 * K)
    latin = lambda c: unicodedata.name(c, "").startswith("LATIN")
    half = [chr(c) for c in cmap if hmtx[cmap[c]][0] == EM // 2 and unicodedata.category(chr(c))[0] == "L" and not 0xFF00 <= c < 0xFFF0 and (c in in_mono or latin(chr(c)))]
    wanted = [c for c in half if c not in parts and latin(c) and "\u031b" not in unicodedata.normalize("NFD", c)]
    like = {c: c for c in LETTERS}
    for c, (contours, advance, one) in composed(parts, monos[weight], weight, 0, wanted).items():
        made[c] = contours, advance
        like[c] = one

    for c in half:
        if c in made or ord(c) not in in_mono or c in "ªº" or unicodedata.category(c) == "Lm" or bounds(raws[weight](c) or [[(0, 0, True)]])[1] >= 250:
            continue
        try:
            made[c] = letter(c, weight, raws, WIDER_OTHERS[not c.isupper()], STROKE[weight])
        except ValueError:
            # The outlines of the two weights do not match.
            try:
                made[c] = placed(c, [[(x * K * 0.93, y * K, on) for x, y, on in contour] for contour in raws[weight](c)])
            except ValueError:
                # A raised sign, without anything in the height of the letters, stays.
                pass
    return made, like


def halves(font):
    """What lets an app set brackets and stops in half their width where several meet, as in "。」「". Alone they keep their width."""
    glyf, hmtx, rows = font["glyf"], font["hmtx"], {"open": [], "close": [], "middle": []}
    for c, name in sorted(font.getBestCmap().items()):
        kind = {"Ps": "open", "Pe": "close"}.get(unicodedata.category(chr(c)), "close" if chr(c) in "、。，．" else "middle" if chr(c) in "・：；" else None)
        if not kind or not (0x3000 <= c < 0x3100 or 0xFF00 <= c < 0xFF61) or hmtx[name][0] != EM:
            continue
        left, right = glyf[name].xMin, EM - glyf[name].xMax
        if {"open": left, "close": right, "middle": 2 * min(left, right)}[kind] >= EM // 2:
            rows[kind].append(name)
    half = EM // 2
    move = {"open": -half, "close": 0, "middle": -half // 2}
    return "feature halt {\n" + "".join(f"  pos [{' '.join(names)}] <{move[kind]} 0 {-half} 0>;\n" for kind, names in rows.items()) + "} halt;\n"


def outside(font):
    """Room at both ends of a slanted word. Apps lay out Japanese apart from letters, so a pair of both is never seen; a letter without a neighbour of its own kind is."""
    cmap, glyf, hmtx = font.getBestCmap(), font["glyf"], font["hmtx"]
    wide = {g for g in font.getGlyphOrder() if hmtx[g][0] >= EM * 0.98} | {g for c, g in cmap.items() if 0x3000 <= c < 0xA000 or 0xFF00 <= c < 0xFFF0}
    # Latin letters and figures only: the web files keep Greek and Cyrillic apart from the space and from each other, which would open their words.
    slanted = sorted({g for c, g in cmap.items() if chr(c).isalnum() and (c < 0x250 or 0x1E00 <= c < 0x1F00) and g not in wide and glyf[g].numberOfContours})
    narrow = sorted(set(cmap.values()) - wide)

    def steps(side, free):
        keep, most = OUTSIDE[side]
        out = {}
        for g in slanted:
            more = min(most, max(0, round((keep - free(g) / K) / 5) * 5))
            if more:
                out.setdefault(more, []).append(g)
        return sorted(out.items())

    ends = "".join(f"  pos [{' '.join(g)}] {round(v * K)};\n" for v, g in steps("end", lambda g: hmtx[g][0] - glyf[g].xMax))
    starts = "".join(f"  pos [{' '.join(g)}] <{round(v * K)} 0 {round(v * K)} 0>;\n" for v, g in steps("start", lambda g: glyf[g].xMin))
    return f"""@NARROW = [{' '.join(narrow)}];
@SLANTED = [{' '.join(slanted)}];
lookup ENDS {{
{ends}}} ENDS;
lookup STARTS {{
{starts}}} STARTS;
feature dist {{
  lookup LAST {{ ignore pos @SLANTED' @NARROW; pos @SLANTED' lookup ENDS; }} LAST;
  lookup FIRST {{ ignore pos @NARROW @SLANTED'; pos @SLANTED' lookup STARTS; }} FIRST;
}} dist;
"""


def sides(lines, advance):
    """The white at the left and at the right of a shape at every height, and the least of it near there."""
    left, right = [], []
    for height in HEIGHTS:
        y = height * K
        xs = [ax + (bx - ax) * (y - ay) / (by - ay) for line in lines for (ax, ay), (bx, by) in zip(line, line[1:] + line[:1]) if (ay < y) != (by < y)]
        left.append(min(xs) / K if xs else 999)
        right.append(advance / K - max(xs) / K if xs else 999)
    near = lambda v: [min(v[max(0, i - 3): i + 4]) for i in range(STEPS)]
    return left, right, near(left), near(right)


def pair(a, b, profile):
    """What two characters come closer, or go apart if it is more than 0, per 1000."""
    rows = [i for i, y in enumerate(HEIGHTS) if 0 < y < (730 if a.isupper() and b.isupper() else 550)]
    white = sum(min(230, profile[a][1][i] + profile[b][0][i]) for i in rows) / len(rows)
    closest = min(u + v for u, v in zip(profile[a][3], profile[b][2]))
    if a in "([{" or b in "([{":
        return max(0, BRACKET - closest) if b == "j" else 0
    # Closer where two shapes leave more white than two stems do.
    value = -min(120, max(0, white - 180) * 0.9, max(0, closest - 62))
    if b == ")":
        return max(value, BRACKET - closest)
    if a.isupper() and b.isalpha():
        # An arm of a capital keeps clear of a stem as tall as itself, as in "Th".
        stems = a in "HIJMNU" or b in "bhijklBDEFHIKLMNPRU"
        least = 124 if stems else 62
        value = min(40, least - closest) if closest < least and stems else max(value, min(0, least - closest))
        if a in "CEFLZ" and b.islower() and not stems:
            # So do its lips and arms of a round letter, as in "Ed" and "Co".
            least = 88 if a == "F" else 112
            value = min(20, least - closest) if closest < least else max(value, least - closest)
    if not (a.islower() and b.islower()):
        return value

    # Every gap of a word gets about the same white, so that it reads as one; an opening counts up to 150 deep.
    small = [i for i, y in enumerate(HEIGHTS) if 0 < y < 550]
    right, left = [profile[a][1][i] for i in small], [profile[b][0][i] for i in small]
    white = sum(min(u, min(right) + 150) + min(v, min(left) + 150) for u, v in zip(right, left)) / len(small)
    even, arm, near, arms = 183, 112, 84, 66
    # Only an arm of the left letter needs more room before a stem, as in "ri"; two arms may come closer, as in "tt".
    if (a in STEM_AT_RIGHT) != (b in STEM_AT_LEFT):
        least = arm + (8 if a in "rf" and b in STEM_AT_LEFT else 0)
        more = min(max(0, least - closest), 30) if b in STEM_AT_LEFT and a in "rftklcxz" else 0
    else:
        least = arms if a in "rftvwxyzk" and b in "ftvwxyz" else near
        more = max(0, arms - closest)
    if not more:
        # What a round side gave up stays given up.
        least -= ROUND * ((a in ROUND_AT_RIGHT) + (b in ROUND_AT_LEFT))
    if {a, b} & set("vwyx"):
        # Beside a slanted stroke the same white looks wider, most of all next to a stem, as in "av".
        even, least = even - 12, min(least, near)
    if a == "k" and b not in STEM_AT_LEFT:
        # Its waist is open.
        least -= 16
    if a == "c" and b in "lbhk":
        # Too close to a tall stem the "c" closes into a "d".
        least = arm + (16 if b == "l" else 24)
        more = max(0, least - closest)
    if a == "l" and b in STEM_AT_LEFT:
        more = max(0, arm + 8 - closest)
    if a in "ij" and b == "l":
        # The dot stands beside the bar of the "l".
        more = max(more, arm - closest)
    if a in "cef" and b in "cdegoqas":
        # The lips of an open letter keep clear of the next one, as in "ed" and "ce".
        least = 98 if b in "as" or a == "f" else 106
        more = max(0, least - closest)
    if b == "j":
        more = max(0, 30 - closest)
    return more or -min(60, max(0, white - even) * 0.85, max(0, closest - least))


def spacing(font, made, like, upright):
    """The spacing of pairs; upright gives the contours of a sign, as if it stood upright."""
    cmap, hmtx = font.getBestCmap(), font["hmtx"]
    chars = [c for c in LETTERS if c not in UNPAIRED] + PAIRED_SIGNS
    profile = {}
    for c in chars:
        # Letters are measured as tall as in JetBrains Mono.
        contours = made[c][0] if c in made else [[(x, y / TALL, on) for x, y, on in contour] for contour in upright(c)]
        profile[c] = sides([flat(contour) for contour in contours], hmtx[cmap[ord(c)]][0])
    # The tip of ")" is above the heights that are measured, but not far from the arm of an "f".
    tip = min(x for contour in upright(")") for x, y, _ in contour if y > HIGH * TALL * K) / K
    near_left = profile[")"][2]
    near_left[-4:] = [min(x, tip) for x in near_left[-4:]]
    # The pairs would take back what the "i" got.
    left, right, near_left, near_right = profile["i"]
    profile["i"] = left, [x - AFTER_I for x in right], near_left, [x - AFTER_I for x in near_right]

    beside, code, rules = {cmap[ord(c)] for c in BESIDE}, "", ""
    for c in chars:
        names = [cmap[ord(c)]] + sorted({cmap[ord(k)] for k, one in like.items() if one == c and k != c})
        code += f"@Lu{ord(c):04X} = [{' '.join(n for n in names if n not in beside)}];\n@Ru{ord(c):04X} = [{' '.join(names)}];\n"
    for a in chars:
        for b in chars:
            if a in PAIRED_SIGNS and b in PAIRED_SIGNS:
                continue
            value = pair(a, b, profile)
            if abs(value) >= 5:
                rules += f"  pos @Lu{ord(a):04X} @Ru{ord(b):04X} {round(round(value) * K)};\n"
    return f"{code}feature kern {{\n{rules}}} kern;\n"


def build(style):
    weight, italic = "Bold" if style.startswith("Bold") else "Regular", style.endswith("Italic")
    font, monos = cells(style), {w: TTFont(f"/work/sources/JetBrainsMonoNL-{w}.ttf") for w in WEIGHTS}
    cmap, glyf, hmtx, vmtx = font.getBestCmap(), font["glyf"], font["hmtx"], font["vmtx"]
    made, like = draw_letters(font, monos, weight)

    # How far the italics lean, and the height at which a letter stands where it stood upright.
    slope, turn = 0, 0
    if italic:
        slope, leaning = -tan(radians(font["post"].italicAngle)), TTFont(f"/work/sources/JetBrainsMonoNL-{style}.ttf")
        foot = lambda f: min(x for contour in contours_of(f, f.getGlyphSet(), f.getBestCmap()[ord("H")]) for x, y, _ in contour if y < 1)
        turn = (foot(monos[weight]) - foot(leaning)) / tan(radians(9)) * K * TALL

    def lean(contours, slope=slope):
        return [[(x + slope * (y - turn), y, on) for x, y, on in contour] for contour in contours]

    def put(c, contours, advance):
        name = cmap[ord(c)]
        top = vmtx[name][1] + (glyf[name].yMax if glyf[name].numberOfContours else 0)
        glyf[name] = new = make_glyph(contours)
        new.recalcBounds(glyf)
        hmtx[name] = advance, new.xMin
        vmtx[name] = vmtx[name][0], top - new.yMax

    done = set()
    for c, (contours, advance) in made.items():
        # Several letters share a shape, such as the Latin and the Greek "µ".
        if cmap[ord(c)] not in done:
            done.add(cmap[ord(c)])
            put(c, lean(rounded([[(x, y * TALL, on) for x, y, on in contour] for contour in contours])), advance)
    shapes = font.getGlyphSet()
    drawn = lambda c: contours_of(font, shapes, cmap[ord(c)])
    for c, (left, right) in {**SIGNS, **TRIMMED}.items():
        # What BIZ UDGothic has full-width stays so, such as "…".
        if cmap[ord(c)] in done or c not in TRIMMED and hmtx[cmap[ord(c)]][0] != EM // 2:
            continue
        done.add(cmap[ord(c)])
        contours = drawn(c)
        low, _, high, _ = bounds(contours if c in TRIMMED else lean(contours, -slope))
        put(c, [[(x - low + left * K, y, on) for x, y, on in contour] for contour in contours], round(high - low + (left + right) * K))
    put(DASH, drawn(LINE), EM)
    for c in (0x20, 0xA0):
        hmtx[cmap[c]] = round(SPACE * K), 0

    code = spacing(font, made, like, lambda c: lean(drawn(c), -slope)) + halves(font) + (outside(font) if italic else "")
    addOpenTypeFeaturesFromString(font, "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n" + code, tables=["GPOS"])

    rename(font, style)
    os2 = font["OS/2"]
    os2.sxHeight, os2.sCapHeight = glyf[cmap[ord("x")]].yMax, glyf[cmap[ord("H")]].yMax
    os2.recalcAvgCharWidth(font)
    os2.panose.bProportion, font["post"].isFixedPitch = 0, 0
    font.save(f"/work/build/{FAMILY}-{style}.ttf")
    return f"{FAMILY}-{style}: {len(font.getGlyphOrder())} glyphs, {len(cmap)} characters, {len(done)} drawn for text"


if __name__ == "__main__":
    styles = sys.argv[1:] or STYLES
    os.makedirs("/work/build", exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, styles):
            print(line)
