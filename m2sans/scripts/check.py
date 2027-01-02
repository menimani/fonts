"""Checks the built fonts: check.py [style ...]

The font of cells.py is checked against its sources, and the built font against that one.
"""

import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor

from fontTools.ttLib import TTFont

sys.path.insert(0, "/work/scripts")
from build import BESIDE, DASH, FAMILY, LINE, SIGNS, SPACE, STROKE, TRIMMED
from cells import EM, K, MIDDLE, STYLES, cells, contours_of, crossings
from check_cells import check_cells
from letters import LETTERS, WIDER
from outlines import bounds
from stems import stem

# Two letters, figures, stops or brackets come no closer than this, per 1000. Signs that fill their cell, such as "&" and "%", may.
CLOSEST, CLOSE_SIGNS = 20, ".,:;!?'\"-()[]{}"


def edges(contours):
    """The leftmost and rightmost point of a shape in every band of 40."""
    left, right = {}, {}
    for contour in contours:
        for (x, y, _), (u, v, _) in zip(contour, contour[1:] + contour[:1]):
            steps = int(abs(v - y) / 20) + 1
            for i in range(steps + 1):
                band, at = round((y + (v - y) * i / steps) / 40), x + (u - x) * i / steps
                left[band], right[band] = min(left.get(band, 9e9), at), max(right.get(band, -9e9), at)
    return left, right


def lookups(font, feature):
    """The subtables of a feature of GPOS, one list for each lookup."""
    table = font["GPOS"].table
    found = sorted({i for record in table.FeatureList.FeatureRecord if record.FeatureTag == feature for i in record.Feature.LookupListIndex})
    return [[getattr(sub, "ExtSubTable", sub) for sub in table.LookupList.Lookup[i].SubTable] for i in found]


def spaced(subs, left, right):
    """What the spacing of pairs adds between two glyphs, per 1000."""
    for sub in subs:
        if left not in sub.Coverage.glyphs:
            continue
        if sub.Format == 1:
            record = next((one for one in sub.PairSet[sub.Coverage.glyphs.index(left)].PairValueRecord if one.SecondGlyph == right), None)
            if record is None:
                continue
            value = record.Value1
        else:
            value = sub.Class1Record[sub.ClassDef1.classDefs.get(left, 0)].Class2Record[sub.ClassDef2.classDefs.get(right, 0)].Value1
        return getattr(value, "XAdvance", 0) / K if value else 0
    return 0


def substitutions(font):
    """What every feature replaces, in every script and language."""
    table, found = font["GSUB"].table, {}
    for record in table.ScriptList.ScriptRecord:
        for tag, system in [("", record.Script.DefaultLangSys), *((one.LangSysTag, one.LangSys) for one in record.Script.LangSysRecord)]:
            for i in system.FeatureIndex if system else []:
                feature = table.FeatureList.FeatureRecord[i]
                found[record.ScriptTag, tag, feature.FeatureTag] = [
                    sorted((k, v) for sub in table.LookupList.Lookup[n].SubTable for k, v in getattr(getattr(sub, "ExtSubTable", sub), "mapping", {}).items())
                    for n in feature.Feature.LookupListIndex]
    return found


def check(style):
    target, weight, italic = f"{FAMILY}-{style}", "Bold" if style.startswith("Bold") else "Regular", style.endswith("Italic")
    font, before = TTFont(f"/work/build/{target}.ttf"), cells(style)
    results = [(good, f"before the letters are drawn: {text}", more) for good, text, more in check_cells(before, style)]
    ok = lambda text, good, more="": results.append((bool(good), text, more))
    cmap, old, hmtx, glyf = font.getBestCmap(), before.getBestCmap(), font["hmtx"], font["glyf"]
    shapes, old_shapes = font.getGlyphSet(), before.getGlyphSet()
    advance = lambda c: hmtx[cmap[ord(c)]][0]
    drawn = lambda c: contours_of(font, shapes, cmap[ord(c)])

    ok("the same characters", set(cmap) == set(old))
    same = lambda c: glyf[cmap[c]] == before["glyf"][old[c]] and all(font[t][cmap[c]] == before[t][old[c]] for t in ("hmtx", "vmtx"))
    changed = {chr(c) for c in cmap if c not in old or not same(c)}
    named = {*SIGNS, *TRIMMED, DASH, " ", "\u00a0"}
    odd = [c for c in changed if unicodedata.category(c)[0] != "L" and c not in named]
    ok("only letters and the named signs changed", not odd and set(LETTERS) <= changed, odd[:30])
    odd = [c for c in changed if c.isdigit() or 0x2E80 <= ord(c) < 0xFFF0 and not 0xA700 <= ord(c) < 0xAB70 and not 0xFB00 <= ord(c) < 0xFB50]
    ok("figures, full-width characters and Japanese are as before", not odd, odd[:30])

    def form(one, sets, name):
        contours = contours_of(one, sets, name)
        low = bounds(contours)[0]
        return [[(x - low, y, on) for x, y, on in contour] for contour in contours]

    def like(a, b):
        """Whether the sign a has the shape that b had, wherever it stands."""
        new, was = form(font, shapes, cmap[ord(a)]), form(before, old_shapes, old[ord(b)])
        return [len(c) for c in new] == [len(c) for c in was] and all(abs(p[0] - q[0]) <= 1 and p[1:] == q[1:] for c, d in zip(new, was) for p, q in zip(c, d))

    bent = [c for c in (*SIGNS, *TRIMMED) if not like(c, c)]
    ok("signs keep their shape", not bent, bent)
    ok("signs lost the room of a full cell", all(advance(c) < EM // 2 for c in TRIMMED), {c: round(advance(c) / K) for c in TRIMMED})
    ok("the long dash is the full-width line", like(DASH, LINE) and advance(DASH) == EM and glyf[cmap[ord(DASH)]].xMin <= 0 and glyf[cmap[ord(DASH)]].xMax >= EM)
    ok("the space has its width", advance(" ") == advance("\u00a0") == round(SPACE * K), advance(" ") / K)
    figures = {advance(c) for c in "0123456789"}
    ok("figures are equally wide", figures == {EM // 2}, figures)
    empty = [c for c in changed if c not in " \u00a0" and not drawn(c)]
    ok("no shape was lost", not empty, empty[:30])
    far = [c for c in changed if c not in " \u00a0" and (glyf[cmap[ord(c)]].xMin < -95 * K or glyf[cmap[ord(c)]].xMax > advance(c) + 95 * K)]
    ok("no shape is far outside its place", italic or not far, far[:30])
    hinted = [c for c in changed if glyf[cmap[ord(c)]].numberOfContours and glyf[cmap[ord(c)]].program.getBytecode()]
    ok("no hints of other shapes are left", not hinted, hinted[:30])

    tall = {c: round(glyf[cmap[ord(c)]].yMax / K) for c in "HIExz"}
    ok("letters have the chosen height", tall["H"] == tall["I"] == tall["E"] and tall["x"] == tall["z"] and abs(tall["H"] - 701) < 5 and abs(tall["x"] - 528) < 5, tall)
    thick = {c: round(stem(font, c)) for c in "nhuHL"}
    ok("strokes are as thick as chosen", all(abs(v - STROKE[weight]) < 6 for v in thick.values()), thick)
    if not italic:
        # Across the stroke at its foot, in its middle and at its top: an "i" is bare, an "l" has a foot at the right and a bar at the left.
        foot, middle, head = ({c: [round(x / K) for x in crossings(drawn(c)[:1], y * K)] for c in "il"} for y in (30, 300, 660))
        ok("an i is a bare stroke", foot["i"] == middle["i"], (foot["i"], middle["i"]))
        ok("an l has a foot at the right and a bar at the left", foot["l"][1] > middle["l"][1] + 40 and head["l"][0] < middle["l"][0] - 30 and abs(foot["l"][0] - middle["l"][0]) < 12 and abs(head["l"][1] - middle["l"][1]) < 12, (foot["l"], middle["l"], head["l"]))
        leaning = []
        for c in "'\"":
            for contour in drawn(c):
                low, _, high, top = bounds([contour])
                points = [x for x, y, _ in contour if y > top - 30 * K]
                if abs(sum(points) / len(points) - (low + high) / 2) > 3 * K:
                    leaning.append(c)
        ok("the quotes of programs stand upright", not leaning, leaning)

    now, had = substitutions(font), substitutions(before)
    ok("what features replace is as before", had and all(now.get(k) == v for k, v in had.items()), [k for k, v in had.items() if now.get(k) != v])
    ok("no letter changes its shape beside another", not {"liga", "calt", "clig"} & {k[2] for k in now})
    tags = {record.FeatureTag for record in font["GPOS"].table.FeatureList.FeatureRecord}
    ok("only the italics open the ends of a word", tags == {"kern", "halt"} | ({"dist"} if italic else set()), tags)

    (kern,) = lookups(font, "kern")
    between = lambda a, b: spaced(kern, cmap[ord(a)], cmap[ord(b)])
    ascii_ = [chr(c) for c in range(33, 127) if chr(c).isalnum() or chr(c) in CLOSE_SIGNS]
    side, close = {c: edges(drawn(c)) for c in ascii_}, []
    for a in ascii_:
        for b in ascii_:
            gaps = [advance(a) - x + side[b][0][z] for y, x in side[a][1].items() for z in (y - 1, y, y + 1) if z in side[b][0]]
            if gaps and min(gaps) / K + between(a, b) < CLOSEST:
                close.append(a + b)
    ok("no letters, figures, stops or brackets come too close", not close, " ".join(close[:40]))
    alone = []
    for c in changed:
        first, *signs = unicodedata.normalize("NFD", c)
        # Letters with a horn, such as "ơ", have no pairs.
        if signs and "\u031b" not in signs and first in WIDER and (between("Y", c) != between("Y", first) or any(between(c, after) != (0 if c in BESIDE else between(first, after)) for after in "T.")):
            alone.append(c)
    ok("a letter with a mark is spaced like the letter", not alone and between("Y", "ā") < 0 and between("ř", ".") < 0, "".join(alone))

    (halt,), names, outs = lookups(font, "halt"), {name: chr(c) for c, name in cmap.items()}, []
    half = {names[name]: sub.Value if sub.Format == 1 else sub.Value[i] for sub in halt for i, name in enumerate(sub.Coverage.glyphs)}
    for c, value in half.items():
        shape, shift = glyf[cmap[ord(c)]], getattr(value, "XPlacement", 0)
        if advance(c) + value.XAdvance != EM // 2 or shape.xMin + shift < 0 or shape.xMax + shift > EM // 2:
            outs.append(c)
    ok("brackets and stops fit into half their width", set("「」『』（）【】〈〉《》〔〕［］｛｝、。，．・：；") <= set(half) and not outs, outs)

    texts = {record.nameID: record.toUnicode() for record in font["name"].names}
    ok("the name is right and no name of a source is used as one", texts[1] == FAMILY and texts[6] == target and texts[2].replace(" ", "") == style, texts[4])
    ok("licence and authors are named", all(t in texts[0] for t in ("JetBrains Mono Project Authors", "BIZ UDGothic Project Authors", "menimani")) and "Open Font License" in texts[13])
    os2, hhea, flags = font["OS/2"], font["hhea"], font["OS/2"].fsSelection
    centre = lambda up, down: abs((up - down) / 2 - MIDDLE * K) < 3
    ok("text stands in the middle of the line", centre(os2.usWinAscent, os2.usWinDescent) and centre(hhea.ascent, -hhea.descent))
    ok("style flags", bool(flags & 1) == italic and bool(flags & 32) == (weight == "Bold") and bool(flags & 64) == (style == "Regular") and font["head"].macStyle == (weight == "Bold") + 2 * italic)
    ok("only the italics lean", (font["post"].italicAngle < 0) == italic, font["post"].italicAngle)
    ok("not marked as monospaced", not font["post"].isFixedPitch and os2.panose.bProportion != 9)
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
