# m2sans

A Japanese font for everyday text and screens, with proportional letters: Regular, Bold, Italic and Bold Italic.

![m2sans](docs/sample.png)

## Install

Take `m2sans.zip` from the [releases](https://github.com/menimani/fonts/releases?q=m2sans), unpack it, select the four `.ttf` files and choose Install. Close the programs that use the font and open them again.

## Design

- The font starts as [m2code](https://github.com/menimani/fonts/tree/main/m2code), JetBrains Mono NL over BIZ UDGothic. Figures, full-width characters and Japanese are the same in both, so every kana is as wide as a kanji.
- The half-width letters are drawn anew for text, without what only fills a cell. The i is a bare stroke with its dot, the l has a short bar at its top left and a short foot at its bottom right, and the arms of the k meet its stem.
- The strokes are about as thick as those of the kanji. They come from going between the Regular and Bold of JetBrains Mono, so the joints stay clean. The corners are slightly rounded.
- Letters with marks, such as `ō`, `ł` and `ğ`, are the same letters with the marks of JetBrains Mono.
- Pairs are spaced so that a word reads as one and letters do not run together, as in "cl" and "ri". No letter changes its shape beside another.
- Signs between words lose the room of a cell. `°`, `‐` and `—` are made from BIZ UDGothic.
- Where brackets and stops meet, as in 。」「, an app may set them in half their width. The font has the feature `halt` for that, which browsers such as Edge use on their own.
- The zero is an oval, unlike the boxy O, with a slash from side to side. All figures are equally wide.
- The long vowel mark ー begins with a short stroke from above, so that it differs from the kanji 一.
- In the italics only what comes from JetBrains Mono leans. A slanted word keeps some room beside Japanese.
- Kanji that BIZ UDGothic lacks are left to the next font of the system.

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
| `sources/` | the source fonts: JetBrains Mono NL 2.304 and BIZ UDGothic 1.051 |
| `scripts/build.py`, `scripts/check.py` | the build and its checks |
| `scripts/cells.py`, `scripts/check_cells.py` | the font that it starts from, as in m2code, and the checks of that |
| `scripts/letters.py`, `scripts/marks.py` | the letters for text, and those with marks |
| `samples/` | pages to look at the font with |
| `docs/` | the picture above, and the page it is taken from |

## Release

1. Raise `VERSION` in `scripts/build.py` and merge that.
2. Push a tag with the same number, such as `m2sans-v1.0`. The workflow builds and checks the font and attaches `m2sans.zip` to a release.

## Licence

SIL Open Font License 1.1, see `OFL.txt`. The licences of the source fonts are in `licenses/`.
