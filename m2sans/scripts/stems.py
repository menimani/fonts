"""The thickness of upright strokes, in thousandths of the em, for the checks."""

from fontTools.pens.basePen import BasePen


class Lines(BasePen):
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.lines = []

    def _moveTo(self, p):
        self.first = self.last = p

    def _lineTo(self, p):
        self.lines.append((self.last, p))
        self.last = p

    def _qCurveToOne(self, a, b):
        start = self.last
        for i in range(1, 9):
            t = i / 8
            self._lineTo(tuple((1 - t) ** 2 * start[j] + 2 * t * (1 - t) * a[j] + t * t * b[j] for j in (0, 1)))

    def _closePath(self):
        self._lineTo(self.first)


def stem(font, c, lean=0):
    """The first stroke met a third up a small letter, or 300 up a capital."""
    glyphs, k = font.getGlyphSet(), font["head"].unitsPerEm / 1000
    pen = Lines(glyphs)
    glyphs[font.getBestCmap()[ord(c)]].draw(pen)
    y, start, depth = (300 if c.isupper() else 167) * k, 0, 0
    for x, step in sorted((a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), 1 if b[1] > a[1] else -1) for a, b in pen.lines if (a[1] <= y) != (b[1] <= y)):
        if not depth:
            start = x
        depth += step
        if not depth:
            return (x - start) / k
