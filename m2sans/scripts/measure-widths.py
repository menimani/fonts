"""Writes design/widths.json: the widths of Noto Sans JP that m2sans follows. measure-widths.py <NotoSansJP-VF.ttf>

Only numbers are taken, per 1000 of the em: the advance and the left and right edge of each character.
"""

import json
import sys

from fontTools.subset import Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

codes = [*range(33, 127), 0xA5]
result = {}
for style, weight in (("Regular", 400), ("Bold", 700)):
    font = TTFont(sys.argv[1])
    subsetter = Subsetter()
    subsetter.populate(unicodes=codes)
    subsetter.subset(font)
    font = instantiateVariableFont(font, {"wght": weight})
    cmap, k = font.getBestCmap(), font["head"].unitsPerEm / 1000
    result[style] = {chr(c): [round(v / k) for v in (font["hmtx"][cmap[c]][0], font["glyf"][cmap[c]].xMin, font["glyf"][cmap[c]].xMax)] for c in codes}
with open("/work/design/widths.json", "w", encoding="utf8", newline="\n") as file:
    file.write("{\n" + ",\n".join(f'"{s}": {{\n' + ",\n".join(f"  {json.dumps(c, ensure_ascii=False)}: {v}" for c, v in r.items()) + "\n}" for s, r in result.items()) + "\n}\n")
