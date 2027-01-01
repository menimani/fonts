"""Round the outward corners of an outline, walking along it so that a corner next to a curve
gets the full rounding too. Sharper corners are rounded more, so that no tip looks pointed."""

from math import atan2, cos, degrees, hypot, pi, radians, sin, tan

CIRCLE = [(5 * cos(radians(a)), 5 * sin(radians(a))) for a in range(3, 363, 6)]


def dist(p, q):
    return hypot(p[0] - q[0], p[1] - q[1])


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def unit(p, q):
    length = dist(p, q) or 1
    return ((q[0] - p[0]) / length, (q[1] - p[1]) / length)


def flat(contour):
    """A contour of quadratic curves as straight steps."""
    points, count = [], len(contour)
    for i, (x, y, on) in enumerate(contour):
        if on:
            points.append((x, y))
            continue
        ends = [p if p[2] else ((p[0] + x) / 2, (p[1] + y) / 2) for p in (contour[i - 1], contour[(i + 1) % count])]
        for step in range(9):
            t = step / 8
            points.append(tuple((1 - t) ** 2 * ends[0][k] + 2 * t * (1 - t) * (x, y)[k] + t * t * ends[1][k] for k in (0, 1)))
    return points


def edges(outlines):
    """The steps of all outlines that are not level, as (low, high, x, y, slope, winding)."""
    result = []
    for points in outlines:
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            if ay != by:
                result.append((min(ay, by), max(ay, by), ax, ay, (bx - ax) / (by - ay), 1 if by > ay else -1))
    return result


def ink_around(x, y, steps):
    """How many degrees around a point are inked."""
    near = [step for step in steps if step[0] <= y + 5 and step[1] >= y - 5]
    count = 0
    for dx, dy in CIRCLE:
        px, py, winding = x + dx, y + dy, 0
        for low, high, ax, ay, slope, turn in near:
            if low <= py < high and px < ax + (py - ay) * slope:
                winding += turn
        count += winding != 0
    return 6 * count


def segments(contour):
    points = []
    for i, (x, y, on) in enumerate(contour):
        if not on and not contour[i - 1][2]:
            points.append((*lerp(contour[i - 1], (x, y), 0.5), True))
        points.append((x, y, on))
    first = next(i for i, p in enumerate(points) if p[2])
    points = points[first:] + points[:first] + [points[first]]
    result, i = [], 0
    while i < len(points) - 1:
        size = 1 if points[i + 1][2] else 2
        segment = [p[:2] for p in points[i : i + size + 1]]
        i += size
        if dist(segment[0], segment[-1]) > 0.01:
            result.append(segment)
    return result


def at(s, t):
    return lerp(*s, t) if len(s) == 2 else lerp(lerp(s[0], s[1], t), lerp(s[1], s[2], t), t)


def length(s):
    if len(s) == 2:
        return dist(*s)
    points = [at(s, i / 16) for i in range(17)]
    return sum(map(dist, points, points[1:]))


def split(s, t):
    middle = at(s, t)
    if len(s) == 2:
        return [s[0], middle], [middle, s[1]]
    return [s[0], lerp(s[0], s[1], t), middle], [middle, lerp(s[1], s[2], t), s[2]]


def cut_start(run, d):
    run = list(run)
    while d > 0.01:
        whole = length(run[0])
        if whole <= d and len(run) > 1:
            d -= whole
            run.pop(0)
            continue
        low, high = 0, 1
        for _ in range(20):
            t = (low + high) / 2
            if length(split(run[0], t)[0]) < d:
                low = t
            else:
                high = t
        run[0] = split(run[0], low)[1]
        break
    return run


def backwards(run):
    return [s[::-1] for s in reversed(run)]


def corners(run, steps):
    """The number of each segment that starts at a visible outward corner, with its angle."""
    found = {}
    for i, s in enumerate(run):
        (x, y), b, a = s[0], run[i - 1][-2], s[1]
        angle = degrees((atan2(a[1] - y, a[0] - x) - atan2(b[1] - y, b[0] - x)) % (2 * pi))
        angle = min(angle, 360 - angle)
        if angle >= 150:
            continue
        # The parts of a character overlap; a corner inside another part has more ink around it.
        ink = ink_around(x, y, steps)
        if abs(ink - angle) < 25 or ink < 160 and ink < angle + 40:
            found[i] = angle
    return found


def meet(p, dp, q, dq, corner, d):
    """Where the tangents at both ends of a rounding meet, or the old corner."""
    cross = dp[0] * dq[1] - dp[1] * dq[0]
    if abs(cross) > 1e-6:
        t = ((q[0] - p[0]) * dq[1] - (q[1] - p[1]) * dq[0]) / cross
        m = (p[0] + dp[0] * t, p[1] + dp[1] * t)
        u = (m[0] - q[0]) * dq[0] + (m[1] - q[1]) * dq[1]
        if t > 0 and u > 0 and dist(m, corner) < 0.5 * d:
            return m
    return corner


def turn(before, after):
    return (atan2(after[1], after[0]) - atan2(before[1], before[0]) + pi) % (2 * pi) - pi


def join_tips(contour, d):
    """A tip cut off by a very short edge becomes one corner, to be rounded as such."""
    run, i, joined = segments(contour), 0, False
    while i < len(run) and len(run) > 3:
        s, before, after = run[i], run[i - 1], run[(i + 1) % len(run)]
        i += 1
        if len(s) != 2 or length(s) > 0.35 * d or min(length(before), length(after)) < d / 2:
            continue
        into, along, out = unit(before[-2], before[-1]), unit(*s), unit(after[0], after[1])
        first, second = turn(into, along), turn(along, out)
        if first * second <= 0 or min(abs(first), abs(second)) < radians(15) or not radians(30) < abs(first + second) < radians(170):
            continue
        # Where the two sides would meet, unless that is far off.
        middle = lerp(*s, 0.5)
        corner = meet(s[0], into, s[1], (-out[0], -out[1]), middle, 2 * d)
        before[-1] = after[0] = corner
        i -= 1
        run.remove(s)
        joined = True
    if not joined:
        return contour
    return [p for s in run for p in ([(*s[0], True)] if len(s) == 2 else [(*s[0], True), (*s[1], False)])]


def soften(contours, d):
    contours = [join_tips(contour, d) for contour in contours]
    # Rounding one part can bring out the corner of another that lies just below it.
    for _ in range(4):
        steps, changed = edges([flat(c) for c in contours]), False
        for number, contour in enumerate(contours):
            run = segments(contour)
            angles = corners(run, steps)
            if not angles:
                continue
            found = sorted(angles)
            run = run[found[0] :] + run[: found[0]]
            starts = [i - found[0] for i in found] + [len(run)]
            pieces = [run[a:b] for a, b in zip(starts, starts[1:])]
            reach = [min(1.9 * d, max(0.45 * d, d / tan(radians(angles[i] / 2)))) for i in found]
            cut = []
            for k, piece in enumerate(pieces):
                a, b = reach[k], reach[(k + 1) % len(reach)]
                share = min(1, 0.94 * sum(map(length, piece)) / (a + b))
                cut.append(backwards(cut_start(backwards(cut_start(piece, a * share)), b * share)))
            rounded = []
            for k, piece in enumerate(cut):
                before = cut[k - 1][-1]
                control = meet(before[-1], unit(before[-2], before[-1]), piece[0][0], unit(piece[0][1], piece[0][0]), pieces[k][0][0], d)
                rounded.append((*control, False))
                for s in piece:
                    rounded.append((*s[0], True))
                    if len(s) == 3:
                        rounded.append((*s[1], False))
                rounded.append((*piece[-1][-1], True))
            contours[number], changed = rounded, True
        if not changed:
            break
    return contours


def tidy(contours):
    """Whole coordinates, without repeated points."""
    result = []
    for contour in contours:
        whole = [(round(x), round(y), on) for x, y, on in contour]
        result.append([p for p, before in zip(whole, whole[-1:] + whole[:-1]) if p != before])
    return result
