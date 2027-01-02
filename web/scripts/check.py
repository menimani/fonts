"""Checks public/ against the releases it was cut from. Exit code 1 if anything differs."""
import io
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from fontTools.ttLib import TTFont

from importlib.util import module_from_spec, spec_from_file_location

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = spec_from_file_location(name, os.path.join(HERE, f"{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build, cut = load("build"), load("cut")

FACE = re.compile(r"@font-face\{font-family:(\w+);font-style:(\w+);font-weight:(\d+);font-display:swap;"
                  r"src:url\(\.\.(/files/[^)]+\.woff2)\) format\(\"woff2\"\);unicode-range:([^}]+)\}")


def drawn(font, name):
    """Everything that decides how a glyph looks: points, hints, width and place in vertical text."""
    glyph = font["glyf"][name]
    points, ends, flags = glyph.getCoordinates(font["glyf"])
    program = glyph.program.getBytecode() if hasattr(glyph, "program") else b""
    return list(points), list(ends), bytes(flags), program, font["hmtx"][name], font["vmtx"][name]


def kerning(font):
    """The pairs of characters whose distance the font changes."""
    if "GPOS" not in font:
        return set()
    chars = {}
    for char, name in font.getBestCmap().items():
        chars.setdefault(name, []).append(char)
    pairs = {}
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for table in lookup.SubTable:
            table = getattr(table, "ExtSubTable", table)
            if table.LookupType != 2:
                continue
            for index, first in enumerate(table.Coverage.glyphs):
                if table.Format == 1:
                    for record in table.PairSet[index].PairValueRecord:
                        value = record.Value1.XAdvance if record.Value1 else 0
                        for a in chars.get(first, []):
                            for b in chars.get(record.SecondGlyph, []):
                                pairs.setdefault((a, b), value)
                else:
                    row = table.Class1Record[table.ClassDef1.classDefs.get(first, 0)].Class2Record
                    for second in chars:
                        value = row[table.ClassDef2.classDefs.get(second, 0)].Value1
                        for a in chars.get(first, []):
                            for b in chars[second]:
                                pairs.setdefault((a, b), value.XAdvance if value and hasattr(value, "XAdvance") else 0)
    return {pair for pair, value in pairs.items() if value}


def check(job):
    font, style, data, faces = job
    source = TTFont(io.BytesIO(data))
    cmap = source.getBestCmap()
    problems, where = [], {}
    for path, ranges in faces:
        part = TTFont(os.path.join(build.PUBLIC, path.lstrip("/")))
        part_cmap = part.getBestCmap()
        chars = set()
        for item in ranges.split(","):
            first, _, last = item[2:].partition("-")
            chars.update(range(int(first, 16), int(last or first, 16) + 1))
        if chars != set(part_cmap):
            problems.append(f"{path}: the CSS and the file name different characters")
        if [part[t].__dict__ for t in ("cvt ", "fpgm", "prep")] != [source[t].__dict__ for t in ("cvt ", "fpgm", "prep")]:
            hints = [(source[t].values if t == "cvt " else source[t].program.getBytecode())
                     == (part[t].values if t == "cvt " else part[t].program.getBytecode()) for t in ("cvt ", "fpgm", "prep")]
            if not all(hints):
                problems.append(f"{path}: the hints differ")
        for table, fields in (("hhea", ("ascent", "descent", "lineGap")),
                              ("OS/2", ("sTypoAscender", "sTypoDescender", "sTypoLineGap", "usWinAscent", "usWinDescent", "fsSelection"))):
            for field in fields:
                # An italic that uses the upright file is called italic by the CSS.
                if field != "fsSelection" and getattr(part[table], field) != getattr(source[table], field):
                    problems.append(f"{path}: {field} differs")
        for char in chars:
            if char in where:
                problems.append(f"U+{char:04X} is in two files")
            where[char] = path
            if char in cmap and drawn(part, part_cmap[char]) != drawn(source, cmap[char]):
                problems.append(f"{path}: U+{char:04X} is drawn differently")
    if set(where) != set(cmap):
        problems.append(f"{len(set(cmap) ^ set(where))} characters are missing or too many")
    split = [(a, b) for a, b in kerning(source) if where.get(a) != where.get(b)]
    return f"{font} {style}", len(where), len(kerning(source)), split, problems


def main():
    jobs, used = [], Counter()
    for font in build.fonts():
        sheet = build.sheet(font)
        with open(os.path.join(build.PUBLIC, font, sheet), encoding="ascii") as file:
            css = file.read()
        faces = FACE.findall(css)
        if len(faces) != css.count("@font-face"):
            raise SystemExit(f"{font}: {sheet} has a rule that this check cannot read")
        for name in build.EARLIER:
            with open(os.path.join(build.PUBLIC, font, name), encoding="ascii") as file:
                if file.read() != css:
                    raise SystemExit(f"{font}: {name} is not the same as {sheet}")
        with build.release(font, "ttf") as archive:
            for style, weight, slant in cut.STYLES:
                mine = [(path, ranges) for family, s, w, path, ranges in faces if (family, s, w) == (font, slant, str(weight))]
                used.update(path for path, _ in mine)
                jobs.append((font, style, archive.read(f"{font}-{style}.ttf"), mine))
    failed = False
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        for name, count, pairs, split, problems in pool.map(check, jobs):
            print(f"{'FAIL' if problems or split else 'ok'}  {name}: {count} characters, {pairs} adjusted pairs, {len(split)} of them in two files")
            for line in problems[:10] + [f"  U+{a:04X} U+{b:04X}" for a, b in split[:10]]:
                print("   ", line)
            failed |= bool(problems or split)
    files = {"/" + os.path.relpath(os.path.join(folder, name), build.PUBLIC).replace(os.sep, "/")
             for folder, _, names in os.walk(os.path.join(build.PUBLIC, "files")) for name in names}
    if files != set(used):
        print("FAIL  the files and the CSS do not match")
        failed = True
    sys.exit(failed)


if __name__ == "__main__":
    main()
