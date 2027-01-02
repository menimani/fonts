"""Cuts a released font into small files for websites: cut.py m2sans 0.100

Reads cache/m2sans-0.100.zip and writes dist/m2sans-web.zip. A browser takes only the files that
hold the characters of its page. Every character of a font is in exactly one file. The shapes, the
widths and the hints are those of the release. The same release always gives the same zip.
"""
import hashlib
import io
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
STYLES = [("Regular", 400, "normal"), ("Italic", 400, "italic"), ("Bold", 700, "normal"), ("BoldItalic", 700, "italic")]

# Letters, their punctuation and the signs of sums stay in one file, because the font adjusts the space between them.
LATIN = [(0x0000, 0x024F), (0x0300, 0x036F), (0x1E00, 0x1EFF), (0x2000, 0x20CF), (0x2122, 0x2122), (0x2190, 0x2199),
         (0x2200, 0x22FF)]
# The kana and the full-width signs are on almost every Japanese page.
KANA = [(0x3000, 0x30FF), (0xFF00, 0xFFEF)]
REST = 200


def groups():
    with open(os.path.join(HERE, "groups.txt"), encoding="ascii") as file:
        for line in file:
            if not line.startswith("#"):
                chars = set()
                for part in line.strip().split(","):
                    first, _, last = part.partition("-")
                    chars.update(range(int(first, 16), int(last or first, 16) + 1))
                yield chars


def slices(chars):
    """Every character of the font, in lists that do not overlap."""
    left = set(chars)
    result = []

    def take(name, wanted):
        found = sorted(left & wanted)
        left.difference_update(found)
        if found:
            result.append((name, found))

    for name, ranges in (("latin", LATIN), ("kana", KANA)):
        take(name, {c for first, last in ranges for c in range(first, last + 1)})
    for number, group in enumerate(groups()):
        take(f"g{number}", group)
    rest = sorted(left)
    for start in range(0, len(rest), REST):
        take(f"rest{start // REST}", set(rest[start:start + REST]))
    return result


def unicode_range(chars):
    runs = []
    for c in chars:
        if runs and c == runs[-1][1] + 1:
            runs[-1][1] = c
        else:
            runs.append([c, c])
    return ",".join(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}" for a, b in runs)


def cut(job):
    """One style, cut into its files: a list of (slice, woff2, what the browser draws from it)."""
    data, parts = job
    result = []
    for name, chars in parts:
        font = TTFont(io.BytesIO(data), lazy=True, recalcTimestamp=False)
        options = Options()
        options.layout_features = ["*"]
        options.hinting = True
        options.bidi_closure = False
        options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        options.name_languages = [0x409]
        options.notdef_outline = True
        subsetter = Subsetter(options)
        subsetter.populate(unicodes=chars)
        subsetter.subset(font)
        drawn = hashlib.sha256()
        for tag in ("glyf", "loca", "hmtx", "vmtx", "cvt ", "fpgm", "prep", "GSUB", "GPOS", "cmap"):
            if tag in font:
                drawn.update(tag.encode() + font.getTableData(tag))
        font.flavor = "woff2"
        out = io.BytesIO()
        font.save(out, reorderTables=True)
        result.append((name, out.getvalue(), drawn.hexdigest()))
    return result


def main():
    font, version = sys.argv[1:]
    with zipfile.ZipFile(os.path.join(WEB, "cache", f"{font}-{version}.zip")) as archive:
        sources = {style: archive.read(f"{font}-{style}.ttf") for style, _, _ in STYLES}
        licence = archive.read("OFL.txt")
    parts = {style: slices(TTFont(io.BytesIO(data), lazy=True).getBestCmap()) for style, data in sources.items()}
    jobs = [(style, number) for style in sources for number in range(8)]
    made = {style: {} for style in sources}
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        for (style, _), result in zip(jobs, pool.map(cut, [(sources[s], parts[s][n::8]) for s, n in jobs])):
            made[style].update({name: (woff2, drawn) for name, woff2, drawn in result})

    faces, files, content = {}, {}, {}
    for style, weight, slant in STYLES:
        for name, chars in parts[style]:
            woff2, drawn = made[style][name]
            # The Japanese of an italic is upright, so it uses the file of the upright style.
            if (weight, drawn) not in files:
                digest = hashlib.sha256(woff2).hexdigest()[:10]
                files[weight, drawn] = path = f"files/{font}/{version}/{style.lower()}-{name}.{digest}.woff2"
                content[path] = woff2
            faces.setdefault(name, []).append(
                f"@font-face{{font-family:{font};font-style:{slant};font-weight:{weight};font-display:swap;"
                f"src:url(../{files[weight, drawn]}) format(\"woff2\");"
                f"unicode-range:{unicode_range(chars)}}}")
    # The same slice of the four styles stands together, which compresses well.
    css = "\n".join(face for name in faces for face in faces[name])
    # v0.css is for every version 0.x, v1.css for 1.x, and so on.
    content[f"{font}/v{version.split('.')[0]}.css"] = (
        f"/* {font} {version}, SIL Open Font License 1.1: https://fonts.menimani.jp/{font}/OFL.txt */\n{css}\n").encode("ascii")
    content[f"{font}/OFL.txt"] = licence

    target = os.path.join(WEB, "dist", f"{font}-web.zip")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as archive:
        for path in sorted(content):
            # A fixed date and system, so that the zip depends on the font alone
            entry = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, content[path])
    with open(target, "rb") as file:
        digest = hashlib.sha256(file.read()).hexdigest()
    print(f"{font} {version}: {len(files)} files, {sum(map(len, content.values())) / 1e6:.1f} MB, SHA-256 {digest}")


if __name__ == "__main__":
    main()
