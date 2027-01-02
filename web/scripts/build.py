"""Cuts the released fonts into small files for websites and writes public/.

A browser takes only the files that hold the characters of its page. Every character of a
font is in exactly one file. The shapes, the widths and the hints are those of the release.
"""
import hashlib
import io
import json
import os
import shutil
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
PUBLIC = os.path.join(WEB, "public")
RELEASE = "https://github.com/menimani/fonts/releases/download/{0}-v{1}/{0}.zip"
STYLES = [("Regular", 400, "normal"), ("Italic", 400, "italic"), ("Bold", 700, "normal"), ("BoldItalic", 700, "italic")]

# Letters, their punctuation and the signs of sums stay in one file, because the font adjusts the space between them.
LATIN = [(0x0000, 0x024F), (0x0300, 0x036F), (0x1E00, 0x1EFF), (0x2000, 0x20CF), (0x2122, 0x2122), (0x2190, 0x2199),
         (0x2200, 0x22FF)]
# The kana and the full-width signs are on almost every Japanese page.
KANA = [(0x3000, 0x30FF), (0xFF00, 0xFFEF)]
REST = 200


def release(font, version, sha256):
    """The zip of a release, from cache/ or from GitHub."""
    path = os.path.join(WEB, "cache", f"{font}-{version}.zip")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with urllib.request.urlopen(RELEASE.format(font, version), timeout=60) as response:
            data = response.read()
        with open(path, "wb") as file:
            file.write(data)
    with open(path, "rb") as file:
        data = file.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"{path} is not the release that fonts.json names")
    return zipfile.ZipFile(io.BytesIO(data))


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


def build(font, entry, pool):
    version = entry["version"]
    with release(font, version, entry["sha256"]) as archive:
        sources = {style: archive.read(f"{font}-{style}.ttf") for style, _, _ in STYLES}
        licence = archive.read("OFL.txt")
    parts = {style: slices(TTFont(io.BytesIO(data), lazy=True).getBestCmap()) for style, data in sources.items()}
    jobs = [(style, number) for style in sources for number in range(8)]
    made = {style: {} for style in sources}
    for (style, _), result in zip(jobs, pool.map(cut, [(sources[s], parts[s][n::8]) for s, n in jobs])):
        made[style].update({name: (woff2, drawn) for name, woff2, drawn in result})

    folder = os.path.join(PUBLIC, "files", font, version)
    os.makedirs(folder)
    faces, files = {}, {}
    for style, weight, slant in STYLES:
        for name, chars in parts[style]:
            woff2, drawn = made[style][name]
            # The Japanese of an italic is upright, so it uses the file of the upright style.
            if (weight, drawn) not in files:
                file = f"{style.lower()}-{name}.{hashlib.sha256(woff2).hexdigest()[:10]}.woff2"
                files[weight, drawn] = file
                with open(os.path.join(folder, file), "wb") as out:
                    out.write(woff2)
            faces.setdefault(name, []).append(
                f"@font-face{{font-family:{font};font-style:{slant};font-weight:{weight};font-display:swap;"
                f"src:url(/files/{font}/{version}/{files[weight, drawn]}) format(\"woff2\");"
                f"unicode-range:{unicode_range(chars)}}}")
    os.makedirs(os.path.join(PUBLIC, font))
    with open(os.path.join(PUBLIC, font, "v0.css"), "w", encoding="ascii", newline="\n") as out:
        out.write(f"/* {font} {version}, SIL Open Font License 1.1: https://fonts.menimani.jp/{font}/OFL.txt */\n")
        # The same slice of the four styles stands together, which compresses well.
        out.write("\n".join(face for name in faces for face in faces[name]) + "\n")
    with open(os.path.join(PUBLIC, font, "OFL.txt"), "wb") as out:
        out.write(licence)
    size = sum(os.path.getsize(os.path.join(folder, file)) for file in os.listdir(folder))
    print(f"{font} {version}: {len(files)} files, {size / 1e6:.1f} MB")


def main():
    with open(os.path.join(WEB, "fonts.json"), encoding="utf-8") as file:
        fonts = json.load(file)
    shutil.rmtree(PUBLIC, ignore_errors=True)
    shutil.copytree(os.path.join(WEB, "site"), PUBLIC)
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        for font, entry in fonts.items():
            build(font, entry, pool)


if __name__ == "__main__":
    main()
