# fonts.menimani.jp

The fonts for websites. `m2sans` and `m2code` are cut into small files, and a browser takes only those with the characters of its page.

```html
<link rel="stylesheet" href="https://fonts.menimani.jp/m2sans/v1.css">
<style>body { font-family: m2sans, sans-serif; }</style>
```

For now only menimani.jp, the sites below it and pages on `localhost` may use them. The list is `SITES` in `worker.mjs`.

## Build

`build.py` joins the page and the cut fonts, `m2sans-web.zip` and `m2code-web.zip` of the releases that `fonts.json` names. It needs only Python. Cutting takes longer, so it is done once for each release, by the workflow of the font.

Everything can be run on a computer with Docker and Node, in the folder `web`:

```
docker build -t m2web .
docker run --rm -v "${PWD}:/work" m2web scripts/build.py
docker run --rm -v "${PWD}:/work" m2web scripts/check.py
docker run --rm --network none -v "${PWD}:/work" m2web scripts/cut.py m2sans 1.0
node scripts/check-worker.mjs
node scripts/serve.mjs
```

The result is `public/`. `check.py` compares every character with the release: shape, hints and widths. `cut.py` writes the zip of a release again to `dist/`, always the same one. `serve.mjs` shows the site at http://localhost:8788/.

| | |
|---|---|
| `fonts.json` | the releases to hand out, with the SHA-256 of their zips |
| `scripts/groups.txt` | which characters go into a file together |
| `site/` | the page, its styles (`lib/mil.css` is [Mil](https://design.menimani.jp/mil/)) and the headers |
| `worker.mjs` | who may use the font files |
| `wrangler.jsonc` | the settings for Cloudflare |

## New version of a font

After its release, write the version and the SHA-256 of both zips, which the release page shows, into `fonts.json`, and the version into `site/index.html`. `v1.css` is for every version 1.x and stays for good. `v0.css` is the same file under its earlier name, until no site names it any more (`EARLIER` in `scripts/build.py`).
