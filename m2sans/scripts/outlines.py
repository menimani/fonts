"""Small helpers for outlines."""

from math import hypot


def bounds(contours):
    points = [p for contour in contours for p in contour]
    return [min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)]


def swell(contours, dx, dy):
    """Move every edge outwards by dx and dy."""
    result = []
    for contour in contours:
        points = [p for p, before in zip(contour, contour[-1:] + contour[:-1]) if hypot(p[0] - before[0], p[1] - before[1]) > 0.01]
        moved = []
        for before, p, after in zip(points[-1:] + points[:-1], points, points[1:] + points[:1]):
            a, b = hypot(p[0] - before[0], p[1] - before[1]), hypot(after[0] - p[0], after[1] - p[1])
            n1, n2 = ((before[1] - p[1]) / a, (p[0] - before[0]) / a), ((p[1] - after[1]) / b, (after[0] - p[0]) / b)
            whole = max(0.25, 1 + n1[0] * n2[0] + n1[1] * n2[1])
            moved.append((p[0] + dx * (n1[0] + n2[0]) / whole, p[1] + dy * (n1[1] + n2[1]) / whole, p[2]))
        result.append(moved)
    return result
