"""Small helpers for outlines."""


def bounds(contours):
    points = [p for contour in contours for p in contour]
    return [min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)]
