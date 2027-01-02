# fonts.menimani.jp

The fonts for websites. `m2sans` and `m2code` are cut into small files, and a browser takes only those with the characters of its page.

```html
<link rel="stylesheet" href="https://fonts.menimani.jp/m2sans/v0.css">
<style>body { font-family: m2sans, sans-serif; }</style>
```

For now only menimani.jp, the sites below it and pages on `localhost` may use them. The list is `SITES` in `worker.mjs`.

## Build

It starts from the released zips that `fonts.json` names, taken from `cache/` or from GitHub. Run this in the folder `web`; it needs Docker, and Node for the last two lines.

```
docker build -t m2web .
docker run --rm -v "${PWD}:/work" m2web scripts/build.py
docker run --rm --network none -v "${PWD}:/work" m2web scripts/check.py
node scripts/check-worker.mjs
node scripts/serve.mjs
```

The result is `public/`. `check.py` compares every character with the release: shape, hints and widths. `serve.mjs` shows the site at http://localhost:8788/.

| | |
|---|---|
| `fonts.json` | the releases to hand out |
| `scripts/groups.txt` | which characters go into a file together |
| `site/` | the page, its styles (`lib/mil.css` is [Mil](https://design.menimani.jp/mil/)) and the headers |
| `worker.mjs` | who may use the font files |
| `wrangler.jsonc` | the settings for Cloudflare |

## New version of a font

After its release, write the version and the SHA-256 of the zip into `fonts.json`, and the version into `site/index.html`. `v0.css` is for every version 0.x; version 1.0, the first for every site, gets a `v1.css`.
