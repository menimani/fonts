"""Letters with marks and bars, made from the letters drawn here."""

import unicodedata

from cells import K, contours_of, crossings, rounded
from outlines import bounds

# Letters that JetBrains Mono lacks, too, and the mark that they take from it.
MARKS_LACKING = {"Ǒ": "uni030C.case", "Ǹ": "gravecomb.case", "ǹ": "gravecomb", "Ḿ": "acutecomb.case", "ḿ": "acutecomb"}


def upright(contours, slope):
    return [[(x - slope * y, y, on) for x, y, on in contour] for contour in contours]


def moved(contours, x, y=0):
    return [[(u + x, v + y, on) for u, v, on in contour] for contour in contours]


def composed(made, mono, weight, slope, wanted):
    """The wanted letters as far as they can be made, {letter: (contours, advance, the letter it is spaced like)}.

    The letter itself is always the one of made, which has contours and an advance for each, as in "ō" and "ł". The marks are those
    of mono, JetBrains Mono in the same style."""
    cmap, glyphs, bold, result = mono.getBestCmap(), mono.getGlyphSet(), weight == "Bold", {}
    low_bar, bar = (561, 84) if bold else (570, 75)

    def plain(name):
        return [[(x * K, y * K, on) for x, y, on in contour] for contour in upright(contours_of(mono, glyphs, name), slope)]

    def stem_at(contours, y, last=False):
        """The left and the right edge of the first stem at this height, or of the last one."""
        edges = crossings(contours, y * K)
        return edges[-2:] if last else edges[:2]

    def letter(c):
        contours, advance = made[c]
        return upright(contours, slope), advance

    def finish(c, contours, advance, like, side=12):
        """Makes room where a mark or a bar is wider than its letter."""
        low, _, high, _ = bounds(contours)
        left, right = max(0, side * K - low), max(0, high - advance + side * K)
        result[c] = upright(moved(contours, left), -slope), round(advance + left + right), like

    def marks_of(c, base):
        """The marks of a letter in JetBrains Mono, where they stand there, and the bare letter."""
        glyph = mono["glyf"][cmap[ord(c)]] if ord(c) in cmap else None
        if glyph is not None and glyph.isComposite():
            bare, *parts = [(part.glyphName, part.x, part.y) for part in glyph.components]
            # A letter with two marks is made from one with a mark.
            while mono["glyf"][bare[0]].isComposite():
                first, *more = [(part.glyphName, part.x + bare[1], part.y + bare[2]) for part in mono["glyf"][bare[0]].components]
                bare, parts = first, more + parts
        elif c in MARKS_LACKING:
            bare, parts = (cmap[ord(base)], 0, 0), [(MARKS_LACKING[c], 600, 0)]
        elif c == "ď":
            bare, parts = (cmap[ord(base)], 0, 0), [("uni030C.alt", 600, 0)]
        else:
            # Here the mark has grown together with the letter; what hangs below the line tells where it is.
            name = "uni0328" if "\u0328" in unicodedata.normalize("NFD", c) else "uni0327"
            below = lambda contours: [[p for p in contour if p[1] < -40 * K] for contour in contours if any(p[1] < -40 * K for p in contour)]
            there, here = bounds(below(plain(cmap[ord(c)]))), bounds(below(plain(name)))
            bare, parts = (cmap[ord(base)], 0, 0), [(name, ((there[0] + there[2]) - (here[0] + here[2])) / 2 / K, 0)]
        # An offset along a slanted letter also counts standing upright.
        return [(name, moved(plain(name), (x - slope * y) * K, y * K)) for name, x, y in parts], plain(bare[0])

    for c in wanted:
        base, *signs = unicodedata.normalize("NFD", c)
        if not signs or base not in made:
            continue
        above = signs[0] not in "\u0327\u0328"
        if base in "ij" and above:
            # Without the dot, which is the last contour.
            contours, advance = letter(base)
            contours = contours[:1]
        else:
            contours, advance = letter(base)
        marks, bare = marks_of(c, base)
        drawn = [contour for _, mark in marks for contour in mark]
        low, _, high, _ = bounds(drawn)
        if any(name == "uni030C.alt" for name, _ in marks):
            # Beside the letter: as far from its stem as the mark is from others.
            edge = max(max(crossings(contours, y * K) or [0]) for y in (580, 640, 700))
            shift = edge + (95 if base == "L" else 50) * K - low
        else:
            if base in "ijlLh" and above and not (base in "lL" and signs[0] == "\u0327"):
                at = 300 if base in "ij" else 620
                ours, theirs = sum(stem_at(contours, at)) / 2, sum(stem_at(bare, at)) / 2
                target = ours + (low + high) / 2 - theirs
            else:
                (a, _, b, _), (d, _, e, _) = bounds(contours), bounds(bare)
                target = a + ((low + high) / 2 - d) / (e - d) * (b - a)
            shift = target - (low + high) / 2
        # The second of two marks may reach over the next letter.
        finish(c, contours + moved(drawn, shift), advance, base, -75 if len(signs) > 1 else 12)

    def box(left, low, right, high, rise=0):
        """A bar; rise is how much higher it is at its right end."""
        return ([[(left, low, True), (left, high, True), (right, high + rise, True), (right, low + rise, True)]])

    for c, base, y, reach in (("ħ", "h", low_bar, (62, 150)), ("đ", "d", low_bar, (160, 62)), ("Ħ", "H", 525, (62, 62)), ("Ŧ", "T", 277 if bold else 295, (140, 140)), ("ŧ", "t", 228 if bold else 239, (105, 125))):
        contours, advance = letter(base)
        left, right = stem_at(contours, 600 if base in "hH" else 690 if base == "d" else 200)
        if base == "H":
            right = stem_at(contours, 600, True)[1]
        thick = {"Ħ": 87, "Ŧ": 105, "ŧ": 98}.get(c, bar) if bold else bar
        finish(c, contours + box(left - reach[0] * K, y * K, right + reach[1] * K, (y + thick) * K), advance, base)
    for c, base, reach in (("Ł", "L", (115, 165)), ("ł", "l", (105, 115))):
        contours, advance = letter(base)
        left, right = stem_at(contours, 500)
        middle, slant, low, thick = (left + right) / 2, 0.57 if bold else 0.67, 327 if bold else 338, 115 if bold else 80
        finish(c, contours + box(middle - reach[0] * K, (low - slant * reach[0]) * K, middle + reach[1] * K, (low + thick - slant * reach[0]) * K, slant * sum(reach) * K), advance, base)

    # The hook of "j", cut off inside the stem that it goes on from.
    (body, *_), _ = letter("j")
    first = next(i for i in range(len(body)) if body[i - 1][1] <= 150 * K < body[i][1])
    turned = body[first:] + body[:first]
    hook = [p for p in turned if p[1] <= 150 * K]
    hook = [[(hook[-1][0], 150 * K, True), (hook[0][0], 150 * K, True), *hook]]
    for c, base in (("ŋ", "n"), ("Ŋ", "N")):
        contours, advance = letter(base)
        finish(c, contours + moved(hook, stem_at(contours, 100, True)[1] - stem_at([body], 200)[1]), advance, base)

    dot = letter("·")[0]
    for c, base in (("Ŀ", "L"), ("ŀ", "l")):
        contours, advance = letter(base)
        a, low, b, high = bounds(dot)
        right = stem_at(contours, 346)[1]
        x = (right + bounds(contours)[2]) / 2 + 25 * K if base == "L" else right + 60 * K + (b - a) / 2
        finish(c, contours + moved(dot, x - (a + b) / 2, 346 * K - (low + high) / 2), advance, base, 40)
    for c, parts in (("ĳ", "ij"), ("Ĳ", "IJ"), ("ﬁ", "fi"), ("ﬂ", "fl"), ("ŉ", "’n")):
        (one, width), (two, more) = made[parts[0]], made[parts[1]]
        result[c] = one + moved(two, width), width + more, None
    result["Đ"] = *made["Ð"], "D"
    contours, advance = made["e"]
    _, low, _, high = bounds(contours)
    # Turned around, with its slope.
    result["ə"] = [[(advance - x, low + high - y, on) for x, y, on in contour] for contour in contours], advance, None
    for c, left, right in (("ĸ", 72, 20), ("ſ", 60, 5), ("ƒ", 20, 5)):
        contours = plain(cmap[ord(c)])
        low, _, high, _ = bounds(contours)
        result[c] = upright(rounded(moved(contours, left * K - low)), -slope), round(high - low + (left + right) * K), None
    return {c: one for c, one in result.items() if c in wanted}
