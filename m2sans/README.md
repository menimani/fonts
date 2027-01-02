# m2sans

A proportional Japanese font for everyday text and screens: Regular, Bold, Italic and Bold Italic.

![m2sans](docs/sample.png)

## Install

Take `m2sans.zip` from the [releases](https://github.com/menimani/fonts/releases?q=m2sans), unpack it, select the four `.ttf` files and choose Install. Close the programs that use the font and open them again.

## Design

- Letters, figures and signs are from JetFlex Sans, the proportional JetBrains Mono. Japanese is BIZ UDPGothic, unchanged except for ー.
- Each letter takes the width of the same letter in Noto Sans JP, if its shape allows that. `design/widths.json` holds those widths, written by `scripts/measure-widths.py`; no shape comes from Noto.
- The strokes are as thick as those of the kanji. They come from going between the Regular and Bold of JetFlex Sans, so the joints stay clean; slanted strokes, uneven in the source, are made equal. The corners are slightly rounded.
- The zero is an oval, unlike the boxy O, with a slash from side to side. All figures are equally wide.
- The i ends like the l. In JetFlex Sans it has a foot at the left, which nearly touches the letter before, as in "li".
- The long vowel mark ー begins with a short stroke from above, so that it differs from the kanji 一.
- The full-width letters and figures are drawn like the half-width ones, as tall and as thick as in BIZ UDGothic.
- In the italics only the letters from JetFlex Sans lean.
- Kanji that BIZ UDPGothic lacks are left to the next font of the system.

## Build

Needs only Docker. Run this in the folder `m2sans`:

```
docker build -t m2sans .
docker run --rm --network none -v "${PWD}:/work" m2sans scripts/build.py
docker run --rm --network none -v "${PWD}:/work" m2sans scripts/check.py
```

`build.py Regular` builds one style. The results are in `build/`; the pages in `samples/` show them.

| | |
|---|---|
| `sources/` | the source fonts: JetFlex Sans 0.5, BIZ UDPGothic 1.051 and, for the size of the full-width letters, BIZ UDGothic 1.051 |
| `scripts/build.py`, `scripts/check.py` | the build and its checks |
| `design/widths.json` | the widths of the letters |
| `samples/` | pages to look at the font with |
| `docs/` | the picture above, and the page it is taken from |

## Release

1. Raise `VERSION` in `scripts/build.py` and merge that.
2. Push a tag with the same number, such as `m2sans-v0.100`. The workflow builds and checks the font and attaches `m2sans.zip` to a release.

## Licence

SIL Open Font License 1.1, see `OFL.txt`. The licences of the source fonts are in `licenses/`.
