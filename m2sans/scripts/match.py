"""Gives two weights of a letter the same points, so that a weight between them can be drawn."""

from itertools import combinations
from math import hypot

# Every curve becomes this many pieces.
PIECES = 4


def segments(contour):
    """The parts between two points on the outline: [start, controls...]."""
    first = next(i for i, p in enumerate(contour) if p[2])
    result = []
    for x, y, on in contour[first:] + contour[:first]:
        if on:
            result.append([(x, y)])
        else:
            result[-1].append((x, y))
    return result


def resampled(part, end):
    """A curve as PIECES quadratic pieces; the first point, then the controls and the points between them."""
    start, controls = part[0], part[1:]
    knots = [start] + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(controls, controls[1:])] + [end]

    def at(t):
        i = min(int(t * len(controls)), len(controls) - 1)
        u, a, b, c = t * len(controls) - i, knots[i], controls[i], knots[i + 1]
        return tuple((1 - u) ** 2 * a[k] + 2 * u * (1 - u) * b[k] + u * u * c[k] for k in (0, 1))

    # Equal lengths, so that the pieces of both weights cover the same part of the bend.
    fine = [at(i / 96) for i in range(97)]
    length = [0]
    for a, b in zip(fine, fine[1:]):
        length.append(length[-1] + hypot(b[0] - a[0], b[1] - a[1]))

    def along(share):
        i = next(i for i in range(1, 97) if length[i] >= share * length[-1] - 1e-9)
        u = (share * length[-1] - length[i - 1]) / (length[i] - length[i - 1] or 1)
        return at((i - 1 + u) / 96)

    points = [(*start, True)]
    for i in range(PIECES):
        a, middle, b = (along((i + part) / PIECES) for part in (0, 0.5, 1))
        points.append((2 * middle[0] - (a[0] + b[0]) / 2, 2 * middle[1] - (a[1] + b[1]) / 2, False))
        if i < PIECES - 1:
            points.append((*b, True))
    return points


def without(parts, dropped):
    """The same outline without some of its points; a curve beside one reaches to the next."""
    parts = [list(p) for p in parts]
    for i in sorted(dropped, reverse=True):
        before, gone = parts[i - 1], parts.pop(i)
        if len(before) == 1:
            before += gone[1:]
        elif len(gone) > 1:
            return None
    return parts


def matched_contour(p, q):
    a, b = segments(p), segments(q)
    swap = len(a) < len(b)
    more, fewer = (b, a) if swap else (a, b)
    place = lambda parts: (min(s[0][0] for s in parts), min(s[0][1] for s in parts), max(s[0][0] for s in parts), max(s[0][1] for s in parts))
    (ax, ay, aX, aY), (bx, by, bX, bY) = place(more), place(fewer)
    best = None
    for dropped in combinations(range(len(more)), len(more) - len(fewer)):
        parts = without(more, dropped)
        if not parts:
            continue
        for turn in range(len(fewer)):
            other = fewer[turn:] + fewer[:turn]
            if any((len(s) > 1) != (len(t) > 1) for s, t in zip(parts, other)):
                continue
            cost = sum(hypot((s[0][0] - ax) / (aX - ax) - (t[0][0] - bx) / (bX - bx), (s[0][1] - ay) / (aY - ay) - (t[0][1] - by) / (bY - by)) for s, t in zip(parts, other))
            if best is None or cost < best[0]:
                best = cost, parts, other
    if best is None or best[0] > 0.08 * len(fewer):
        raise ValueError("the outlines of the two weights do not match")
    result = [[point for s, after in zip(parts, parts[1:] + parts[:1]) for point in (resampled(s, after[0]) if len(s) > 1 else [(*s[0], True)])] for parts in best[1:]]
    return result[::-1] if swap else result


def matched(light, bold):
    """Both shapes with the same points."""
    if [[p[2] for p in contour] for contour in light] == [[p[2] for p in contour] for contour in bold]:
        return light, bold
    # A slash has its four corners in both weights, in the same order.
    straight = lambda p, q: len(p) == len(q) == 4 and all(on for _, _, on in p + q)
    pairs = [(p, q) if straight(p, q) else matched_contour(p, q) for p, q in zip(light, bold, strict=True)]
    return [p for p, _ in pairs], [q for _, q in pairs]
