"""Checks the built fonts against their sources: check.py [style ...]"""

import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from math import atan2, degrees, hypot

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem

sys.path.insert(0, "/work/scripts")
from build import BLOCK_CODES, BOXES, CODE_HEIGHT, CODE_WIDTH, CORNER, EM, FAMILY, K, MARKS, MIDDLE, STYLES, WIDE, WIDE_BASE, WIDE_SIZE, WIDE_STROKE, WINDOWS, contours_of, crossings, half_width, source, vertical_forms
from stems import stem


def drawing(font, shapes, name):
    pen = DecomposingRecordingPen(shapes)
    shapes[name].draw(pen)
    return pen.value


def vertical(font):
    """What each glyph becomes in vertical text."""
    table, turned = font["GSUB"].table, {}
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag in ("vert", "vrt2"):
            for i in record.Feature.LookupListIndex:
                for sub in (getattr(one, "ExtSubTable", one) for one in table.LookupList.Lookup[i].SubTable):
                    turned |= getattr(sub, "mapping", {})
    return turned


def flat(contour):
    """A contour as short straight lines; each point with whether it is a corner of the outline."""
    points = []
    for p, q in zip(contour, contour[1:] + contour[:1]):
        points.append(p)
        if not p[2] and not q[2]:
            points.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, True))
    start = next(i for i, p in enumerate(points) if p[2])
    points, line, i = points[start:] + points[:start], [], 0
    while i < len(points):
        a = points[i]
        line.append((a[0], a[1], True))
        if i + 1 < len(points) and not points[i + 1][2]:
            b, c = points[i + 1], points[(i + 2) % len(points)]
            line += [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * c[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * c[1], False) for t in (k / 8 for k in range(1, 8))]
            i += 1
        i += 1
    return [p for p, before in zip(line, line[-1:] + line[:-1]) if hypot(p[0] - before[0], p[1] - before[1]) > 0.5]


def inside(lines, x, y):
    turns = 0
    for line in lines:
        for a, b in zip(line, line[1:] + line[:1]):
            if (a[1] <= y) != (b[1] <= y) and a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) > x:
                turns += 1 if b[1] > a[1] else -1
    return turns != 0


def notches(contours, least=35, most=105):
    """How many corners cut into the ink and can be seen; those where strokes overlap cannot. Narrow crotches, as in "v", do not count."""
    lines, count = [flat(contour) for contour in contours], 0
    for line in lines:
        for a, p, b in zip(line[-1:] + line[:-1], line, line[1:] + line[:1]):
            turn = (degrees(atan2(b[1] - p[1], b[0] - p[0]) - atan2(p[1] - a[1], p[0] - a[0])) + 180) % 360 - 180
            if p[2] and least < turn < most and not all(inside(lines, p[0] + dx * K, p[1] + dy * K) for dx, dy in ((4, 1), (-4, 1), (1, 4), (1, -4), (3, 3), (-3, 3), (3, -3), (-3, -3))):
                count += 1
    return count


def check(style):
    target, weight, italic = f"{FAMILY}-{style}", "Bold" if style.startswith("Bold") else "Regular", style.endswith("Italic")
    font = TTFont(f"/work/build/{target}.ttf")
    base = source(f"BIZUDGothic-{weight}")
    latin = source(f"JetBrainsMonoNL-{style}")
    cmap, base_cmap, latin_cmap, hmtx, glyf = font.getBestCmap(), base.getBestCmap(), latin.getBestCmap(), font["hmtx"], font["glyf"]
    width = lambda c: round(base["hmtx"][base_cmap[c]][0] / K) if c in base_cmap else None
    new = {c for c in latin_cmap if half_width(c, width(c))}
    shapes, base_shapes = font.getGlyphSet(), base.getGlyphSet()
    results = []
    ok = lambda text, good, more="": results.append((bool(good), text, more))
    advance = lambda c: hmtx[cmap[c]][0]
    box = lambda c: glyf[cmap[c]]

    ok("every character of BIZ UD is there", not set(base_cmap) - set(cmap), len(set(base_cmap) - set(cmap)))
    ok("every printable ASCII character comes from JetBrains", all(c in new for c in range(32, 127)))
    # Without the rounding of corners and the strokes given back, the middle of a shape is where the source has it, within 8; rounding shortens a sharp tip a little.
    far = []
    for c in sorted(new - set(BOXES) - set(BLOCK_CODES) - set(range(0xE0B0, 0xE0B4)) - {ord("@")}):
        a, b, k = glyf[cmap[c]], latin["glyf"][latin_cmap[c]], latin["head"].unitsPerEm / 1000
        if b.numberOfContours and max(abs(a.xMin + a.xMax - (b.xMin + b.xMax) / k * CODE_WIDTH * K), abs(a.yMin + a.yMax - (b.yMin + b.yMax) / k * CODE_HEIGHT * K)) > 16 * K:
            far.append(chr(c))
    ok("shapes from JetBrains sit where the source has them", not far, "".join(far[:60]))
    drawn = {ord(c) + 0xFEE0 for c in WIDE} | {CORNER}
    moved = [chr(c) for c in base_cmap if c not in new | drawn and (drawing(font, shapes, cmap[c]) != drawing(base, base_shapes, base_cmap[c]) or advance(c) != base["hmtx"][base_cmap[c]][0])]
    ok("the other shapes of BIZ UD are unchanged", not moved, "".join(moved[:30]))
    plain, marks = TTFont(f"/work/sources/BIZUDGothic-{weight}.ttf"), set()
    for c in MARKS:
        marks |= {base_cmap[ord(c)], *vertical_forms(base, base_cmap[ord(c)])}
    changed = {n for n in plain.getGlyphOrder() if plain["glyf"][n] != base["glyf"][n] or plain["hmtx"][n][0] != base["hmtx"][n][0]}
    ok("of BIZ UD only the long vowel marks are redrawn", changed == marks and len(marks) == 4, sorted(changed ^ marks))
    headless = []
    for c in MARKS:
        for name in (cmap[ord(c)], *vertical_forms(font, cmap[ord(c)])):
            g, down = glyf[name], name != cmap[ord(c)]
            contours, size = contours_of(font, shapes, name), g.yMax - g.yMin if down else g.xMax - g.xMin
            # Across the bar near its beginning, in its middle and near its end, measured from the side to which the head points: up, in vertical text left, and right where the mark lies on its side.
            first, middle, last = ([x if down and c == "ー" else -x for x in crossings(contours, (g.yMax - size * part) if down else (g.xMin + size * part), 0 if down else 1)] for part in (0.03, 0.5, 0.97))
            if min(first) > min(middle) - 60 * K or middle != last:
                headless.append(c + (" in vertical text" if down else ""))
    ok("the long vowel mark begins with a stroke from above, which the kanji 一 does not", not headless and glyf[cmap[0x4E00]] == plain["glyf"][plain.getBestCmap()[0x4E00]], headless)
    turned, base_turned = vertical(font), vertical(base)
    lost = [chr(c) for c in base_cmap if c not in new | drawn and base_cmap[c] in base_turned and (cmap[c] not in turned or drawing(font, shapes, turned[cmap[c]]) != drawing(base, base_shapes, base_turned[base_cmap[c]]))]
    ok("the forms for vertical text are those of BIZ UD", not lost, "".join(lost[:60]))
    own = source(f"JetBrainsMonoNL-{weight}")
    scale_upem(own, EM)
    own_shapes, own_cmap, wrong = own.getGlyphSet(), own.getBestCmap(), {}
    for c in WIDE:
        b, a = box(ord(c) + 0xFEE0), own["glyf"][own_cmap[ord(c)]]
        here, there = contours_of(font, shapes, cmap[ord(c) + 0xFEE0]), contours_of(own, own_shapes, own_cmap[ord(c)])
        if min(b.xMin, EM - b.xMax) < 20 * K or abs(b.xMin + b.xMax - EM) > 4 * K:
            wrong[c] = "not in the middle of its cell"
        elif max(abs(b.yMin / K - a.yMin / K * WIDE_SIZE - WIDE_BASE), abs(b.yMax / K - a.yMax / K * WIDE_SIZE - WIDE_BASE)) > 8:
            wrong[c] = "height"
        elif len(here) != len(there) or notches(here) > notches(there, 25, 130) + 1:
            wrong[c] = "shape"
    ok("full-width letters are drawn like the half-width ones", not wrong, wrong)
    thick_wide = {c: round(stem(font, chr(ord(c) + 0xFEE0))) for c in "HLnhu"}
    ok("full-width strokes are as thick as in BIZ UD", all(abs(v - WIDE_STROKE[weight]) < 6 for v in thick_wide.values()), thick_wide)
    ok("full-width letters fill one cell", all(advance(c) == EM for c in range(0xFF01, 0xFF5F)))
    scale_upem(latin, EM)
    latin_shapes, stepped = latin.getGlyphSet(), []
    for c in sorted(new):
        if unicodedata.category(chr(c))[0] in "LN" and c < 0x250:
            # Narrowing and widening change the angles a little, so the source is counted with some margin.
            before, after = notches(contours_of(latin, latin_shapes, latin_cmap[c]), 25, 130), notches(contours_of(font, shapes, cmap[c]))
            # Steps come in pairs; a single one is a joint of the source that shows a little more.
            if after > before + 1:
                stepped.append(chr(c))
    ok("no corner appeared where strokes join", not stepped, "".join(stepped))
    kana = [c for c in cmap if 0x3041 <= c <= 0x30FF or 0x4E00 <= c <= 0x9FFF]
    ok("no Japanese character comes from JetBrains", not new & set(kana))
    empty = [hex(c) for c in new if not glyf[cmap[c]].numberOfContours and latin["glyf"][latin_cmap[c]].numberOfContours]
    ok("no shape was lost", not empty, empty[:10])
    odd = [hex(c) for c in cmap if advance(c) not in (0, EM // 2, EM)]
    ok("every width is a half or a whole cell", not odd, odd[:10])
    ok("half-width characters are half as wide as a kanji", all(advance(c) == EM // 2 for c in new) and advance(ord("日")) == EM)
    ok("line drawing and blocks are complete and half-width", all(c in new for c in [*BOXES, *BLOCK_CODES]))
    up, down = (MIDDLE + sum(WINDOWS) / 2) * K, (MIDDLE - sum(WINDOWS) / 2) * K
    good, bad, corner, line = box(0x2713), box(0x2717), box(CORNER), box(0x2514)
    ok("✓ is as large as ✗ and takes one cell", advance(0x2713) == EM // 2 and abs((good.xMax - good.xMin) - (bad.xMax - bad.xMin)) < 30 * K and abs((good.yMax - good.yMin) - (bad.yMax - bad.yMin)) < 50 * K)
    ok("⎿ takes one cell and has the lines of └", advance(CORNER) == EM // 2 and max(abs(corner.xMin - line.xMin), abs(corner.xMax - line.xMax)) <= K, [round(v / K) for v in (corner.xMin, corner.xMax, line.xMin, line.xMax)])
    ok("blocks fill the line and reach into the next cell", abs(box(0x2588).yMax - up) < 3 and abs(box(0x2588).yMin - down) < 3 and all(box(c).xMin < -30 * K and box(c).xMax > 530 * K for c in (0x2580, 0x2584, 0x2588)), [round(v / K) for v in (box(0x2588).xMin, box(0x2588).xMax)])
    ends = lambda c: {sum(x1 - x0 for x0, x1 in zip(line[::2], line[1::2])) > 0.4 * EM // 2 for line in (crossings(contours_of(font, shapes, cmap[ord(c)]), y) for y in (down + 20 * K, up - 20 * K))}
    ok("the shades end level with █, above and below", all(ends(c) == {True} for c in "░▒▓"))
    ok("lines reach the next cell and the next line", box(0x253C).xMin <= 0 and box(0x253C).xMax >= EM // 2 and box(0x253C).yMax >= up - 3 and box(0x253C).yMin <= down + 3, [round(v / K) for v in (box(0x253C).yMin, box(0x253C).yMax)])
    ok("no ligatures and no spacing of pairs", "GPOS" not in font and not {"liga", "calt", "clig", "dlig"} & {r.FeatureTag for r in font["GSUB"].table.FeatureList.FeatureRecord})
    ok("marked as monospaced", font["post"].isFixedPitch and font["OS/2"].xAvgCharWidth == EM // 2)
    for c in (48, 0xFF10):
        shape, middle = contours_of(font, shapes, cmap[c]), (box(c).yMin + box(c).yMax) / 2
        # The third and fourth crossings are the slash; a dot would stand still or be missed.
        low, high = (crossings(shape, middle + y * K) for y in (-60, 60))
        ok(f"{chr(c)} has a slash", len(low) == len(high) == 6 and min(high[2] - low[2], high[3] - low[3]) > 30 * K, [[round(v / K) for v in x] for x in (low, high)])
        # All its points are at its two ends; each has to lie between the inner and the outer outline.
        loose = []
        for px, py, _ in shape[2]:
            (left, right), inner = crossings(shape[:1], py + 0.5), crossings(shape[1:2], py + 0.5)
            if not left < px < right or inner and inner[0] < px < inner[1]:
                loose.append((round(px / K), round(py / K)))
        ok(f"the slash of {chr(c)} ends inside the stroke", not loose, loose)
    for zero, o in ((48, 79), (0xFF10, 0xFF2F)):
        # How wide each is near its top, as a part of its full width.
        top = {}
        for c in (zero, o):
            b, line = box(c), crossings(contours_of(font, shapes, cmap[c]), box(c).yMin + (box(c).yMax - box(c).yMin) * 0.9)
            middle = crossings(contours_of(font, shapes, cmap[c]), (b.yMin + b.yMax) / 2)
            top[c] = (line[-1] - line[0]) / (middle[-1] - middle[0])
        ok(f"the outline of {chr(zero)} differs from {chr(o)}", top[o] - top[zero] > 0.12, {chr(c): round(v, 2) for c, v in top.items()})
    tall = {c: (box(ord(c)).yMax / K, latin["glyf"][latin_cmap[ord(c)]].yMax / K * CODE_HEIGHT) for c in "Hx"}
    ok("letters have the chosen height", all(abs(a - b) < 5 for a, b in tall.values()), {c: round(a) for c, (a, _) in tall.items()})
    thick, target_stem = stem(font, "n"), stem(font, "日")
    ok("strokes suit BIZ UD", (72 if weight == "Regular" else 105) < thick < (98 if weight == "Regular" else 135), f"n {thick:.0f}, 日 {target_stem or 0:.0f}")
    names = {r.nameID: r.toUnicode() for r in font["name"].names}
    ok("the name is right and no name of a source is used as one", names[1] == FAMILY and names[6] == target and names[2].replace(" ", "") == style, names[4])
    ok("licence and authors are named", all(t in names[0] for t in ("JetBrains Mono Project Authors", "BIZ UDGothic Project Authors", "menimani")) and "Open Font License" in names[13])
    os2, hhea = font["OS/2"], font["hhea"]
    centre = lambda up, down: abs((up - down) / 2 - MIDDLE * K) < 3
    ok("text stands in the middle of the line", centre(os2.usWinAscent, os2.usWinDescent) and centre(hhea.ascent, -hhea.descent))
    flags = os2.fsSelection
    ok("style flags", bool(flags & 1) == italic and bool(flags & 32) == (weight == "Bold") and bool(flags & 64) == (style == "Regular") and font["head"].macStyle == (weight == "Bold") + 2 * italic)
    ok("only the italics lean", (font["post"].italicAngle < 0) == italic, font["post"].italicAngle)
    return target, results


if __name__ == "__main__":
    styles = sys.argv[1:] or STYLES
    failed = 0
    with ProcessPoolExecutor(4) as pool:
        for target, results in pool.map(check, styles):
            bad = [r for r in results if not r[0]]
            failed += len(bad)
            print(target, f"{len(results) - len(bad)}/{len(results)}", "; ".join(f"{t} {m}" for _, t, m in results if t[:7] in ("letters", "strokes")))
            for _, text, more in bad:
                print("  FAILED:", text, more)
    sys.exit(failed > 0)
