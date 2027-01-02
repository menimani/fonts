# m2code

A monospaced Japanese font for code: Regular, Bold, Italic and Bold Italic. Two half-width characters are exactly as wide as one kanji.

![m2code](docs/sample.png)

## Install

Take `m2code.zip` from the [releases](https://github.com/menimani/fonts/releases?q=m2code), unpack it, select the four `.ttf` files and choose Install. Close the programs that use the font and open them again.

In VS Code: `"editor.fontFamily": "m2code"`.

## Design

- Letters, figures and half-width signs are from JetBrains Mono NL (no ligatures), 83.3% wide and 96% high. Upright strokes get back what narrowing takes, and the corners are slightly rounded. Japanese is BIZ UDGothic, unchanged except for ー.
- The zero is an oval, unlike the boxy O, with a slash from side to side.
- The long vowel mark ー begins with a short stroke from above, so that it differs from the kanji 一.
- The full-width letters and figures are drawn like the half-width ones, as tall and as thick as in BIZ UDGothic.
- Line drawing and blocks are half-width and join across lines. So are `✓`, `✗` and `⎿`.
- In the italics only the letters from JetBrains Mono lean.
- Kanji that BIZ UDGothic lacks are left to the next font of the system.

## Build

Needs only Docker. Run this in the folder `m2code`:

```
docker build -t m2code .
docker run --rm --network none -v "${PWD}:/work" m2code scripts/build.py
docker run --rm --network none -v "${PWD}:/work" m2code scripts/check.py
```

`build.py Regular` builds one style. The results are in `build/`; the pages in `samples/` show them.

| | |
|---|---|
| `sources/` | the source fonts: JetBrains Mono NL 2.304 and BIZ UDGothic 1.051 |
| `scripts/build.py`, `scripts/check.py` | the build and its checks |
| `samples/` | pages to look at the font with |
| `docs/` | the picture above, and the page it is taken from |

## Release

1. Raise `VERSION` in `scripts/build.py` and merge that.
2. Push a tag with the same number, such as `m2code-v0.100`. The workflow builds and checks the font and attaches `m2code.zip` to a release.

## Licence

SIL Open Font License 1.1, see `OFL.txt`. The licences of the source fonts are in `licenses/`.
