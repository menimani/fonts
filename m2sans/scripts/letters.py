"""The letters for text: those of JetBrains Mono without what only fills their cell, each as wide as its shape asks for."""

from cells import K, SOURCE_STROKE, between, fit, weight_for
from match import matched
from outlines import bounds
from soften import flat

WEIGHTS = ("Regular", "Bold")
# How wide each letter becomes, against its shape in the cell of JetBrains Mono.
WIDER = {**dict.fromkeys("bcdeghnopquøðþµß", 0.95), "a": 0.92, **dict.fromkeys("vyx", 0.89), "s": 0.91, "z": 0.91, "k": 0.91, "w": 1.25, "m": 0.81, "æ": 1.3, "œ": 1.3,
         **dict.fromkeys("CDGHNOQUØÐ", 1.11), "A": 1.08, "V": 1.06, "X": 0.99, "Y": 0.96, "Z": 1.04, "B": 1.03, "P": 0.99, "R": 1.02, "S": 1.01, "K": 1.02, "M": 1.24, "W": 1.36,
         "E": 0.92, "F": 0.9, "L": 0.88, "T": 0.96, "J": 0.87, "Þ": 1.02, "Æ": 1.25, "Œ": 1.25}
# Two thin stems look closer than they are, as in "il"; so do they before the "i", as in "mi".
AFTER_I, BEFORE_I = 12, 10
# A round side leaves its corners open, so it stands closer than a stem; so does the left arm of the "t".
ROUND = 12
ROUND_AT_LEFT, ROUND_AT_RIGHT = "cdegoqøœt", "beopøþ"
# These keep the width they are drawn with.
ONCE = "iıIljftr"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzøØðÐþÞßµıæÆœŒ"
# The room at each side of a straight stroke, and how much of the white beside other shapes counts.
# The bold stands as open as the regular; closer, its heavy strokes look crammed.
ROOM = 85, 90
SHARE, DEEPEST, LEAST = 0.85, 95, 22


def on(*points):
    return [(x, y, len(rest) == 0) for x, y, *rest in points]


def plain_shape(c, bold, raw):
    """A letter in the units of JetBrains Mono, without its fillings."""
    if c in "iı":
        a, b = (255.5, 380.5) if bold else (270, 360)
        return [on((a, 0), (a, 550), (b, 550), (b, 0))] + (raw("i")[1:] if c == "i" else [])
    if c == "I":
        a, b, c, d, t = (237.5, 362.5, 148, 452, 113) if bold else (255, 345, 158, 442, 82)
        return [on((c, 0), (c, t), (a, t), (a, 730 - t), (c, 730 - t), (c, 730), (d, 730), (d, 730 - t), (b, 730 - t), (b, t), (d, t), (d, 0))]
    if c == "l":
        # A short bar at the top left and a short foot, the same beside every letter.
        a, b, t, end, head = (208, 333, 113, 395, 147) if bold else (220, 310, 82, 373, 170)
        return [on((a + 50, 0), (a, 0, 0), (a, 50), (a, 730 - t), (head, 730 - t), (head, 730), (b, 730), (b, t), (end, t), (end, 0))]
    if c == "j":
        body = on((200, -180), (200, -67), (226, -67), (274, -67, 0), (330, -10, 0), (330, 39), (330, 550), (455, 550), (455, 36), (455, -64, 0), (335, -180, 0), (233, -180)) if bold else \
            on((195, -180), (195, -98), (214, -98), (276, -98, 0), (345, -30, 0), (345, 31), (345, 550), (435, 550), (435, 31), (435, -66, 0), (315, -180, 0), (214, -180))
        return [body, [(x + (6.5 if bold else 10), y, o) for x, y, o in raw("j")[1]]]
    if c in "tf":
        ends = {("t", False): {47: 118, 520: 428, 515: 420}, ("t", True): {35: 108, 532: 440, 527: 432}, ("f", False): {55: 112, 530: 458}, ("f", True): {49: 104, 536: 474}}[c, bold]
        return [[(ends.get(x, x), y, o) for x, y, o in contour] for contour in raw(c)]
    if c in "kK":
        # A stem and a "<" that touches it; in the cell a short bar joins them.
        return [on(*{
            ("k", False): ((97, 0), (97, 730), (187, 730), (187, 325), (425, 550), (545, 550), (269, 289), (556, 0), (440, 0), (187, 255), (187, 0)),
            ("k", True): ((82, 0), (82, 730), (207, 730), (207, 342), (405, 550), (560, 550), (308, 285), (562, 0), (412, 0), (207, 230), (207, 0)),
            ("K", False): ((92, 0), (92, 730), (182, 730), (182, 420), (440, 730), (547, 730), (253, 377), (555, 0), (450, 0), (182, 335), (182, 0)),
            ("K", True): ((76, 0), (76, 730), (201, 730), (201, 440), (418, 730), (560, 730), (295, 375), (566, 0), (425, 0), (201, 310), (201, 0)),
        }[c, bold])]
    if c == "r":
        return [on((97, 0), (97, 550), (219, 550), (219, 443), (229, 497, 0), (308, 560, 0), (371, 560), (397, 560), (397, 447), (324, 447), (274, 447, 0), (222, 387, 0), (222, 337), (222, 0)) if bold else
                on((112, 0), (112, 550), (202, 550), (202, 445), (211, 498, 0), (287, 560, 0), (351, 560), (372, 560), (372, 479), (323, 479), (264, 479, 0), (202, 411, 0), (202, 350), (202, 0))]
    if c == "m":
        # Two arches of the "n"; the second begins inside the stem of the first.
        (arch,) = raw("n")
        x0, x1, step = (77, 199, 323) if bold else (92, 182, 328)
        rest = [p for p in arch if p[:2] not in ((x0, 0), (x0, 550), (x1, 550))]
        return [arch, [(x + step, y, o) for x, y, o in [(x0, 0, True), (x0, 350, True), *rest]]]
    return raw(c)


def room(contours, high, capital):
    """The white that a letter gets at its left and its right: less, the more its own shape leaves there."""
    lines = [flat(contour) for contour in contours]
    left, right = [], []
    for step in range(40):
        y, xs = (step + 0.5) / 40 * high * K, []
        for points in lines:
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                if (ay < y) != (by < y):
                    xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if xs:
            left.append(min(xs) / K)
            right.append(max(xs) / K)
    low, far, base = min(left), max(right), ROOM[capital]
    give = lambda depths: max(LEAST, base - SHARE * (sum(depths) + DEEPEST * (40 - len(depths))) / 40)
    return low - give([min(DEEPEST, x - low) for x in left]), far + give([min(DEEPEST, far - x) for x in right])


def letter(c, weight, raws, wider, stroke):
    """(contours, advance) of a letter, upright and as tall as in JetBrains Mono. raws gives the shapes of a character in both weights."""
    shapes = [[[(x * K, y * K, o) for x, y, o in contour] for contour in plain_shape(c, w == "Bold", raws[w])] for w in WEIGHTS]
    bold = weight == "Bold"
    own = bounds(shapes[bold])
    shapes = matched(*shapes)
    if c in ONCE:
        # Narrow as it is, the "f" looks thinner than it measures.
        scale, across = 1, weight_for(stroke + (4 if c == "f" else 0))
    else:
        scale, across = fit(c, shapes, SOURCE_STROKE, (own[2] - own[0]) / K * wider, stroke * (0.95 if c == "m" else 1))
    contours = [[(x * scale, y, o) for x, y, o in contour] for contour in between(*shapes, across, float(bold))]
    return placed(c, contours)


def placed(c, contours):
    """The same letter with its room at both sides, and its advance."""
    capital = c.isupper()
    start, end = room(contours, 730 if capital else 550, capital)
    if c in "Jj":
        start -= 14
    if c in "iı":
        start -= BEFORE_I
        end += AFTER_I
    if c in ROUND_AT_LEFT:
        start += ROUND
    if c in ROUND_AT_RIGHT:
        end -= ROUND
    if c == "I":
        start, end = start - 14, end + 14
    return [[(x - start * K, y, o) for x, y, o in contour] for contour in contours], round((end - start) * K)
