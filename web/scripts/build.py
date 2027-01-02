"""Writes public/: the page from site/ and the cut fonts from the releases that fonts.json names.

Cloudflare runs this at every deployment. It needs only Python itself, so nothing is installed there.
"""
import hashlib
import io
import json
import os
import shutil
import urllib.request
import zipfile

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(WEB, "public")
# Sites that still name an earlier CSS get the current one. v0.css goes when no site names it any more.
EARLIER = ["v0.css"]
RELEASE = "https://github.com/menimani/fonts/releases/download"


def fonts():
    with open(os.path.join(WEB, "fonts.json"), encoding="utf-8") as file:
        return json.load(file)


def sheet(font):
    """The CSS of the version that is handed out: v1.css for every 1.x."""
    return f"v{fonts()[font]['version'].split('.')[0]}.css"


def release(font, kind):
    """A zip of a release, from cache/ or from GitHub: the fonts themselves ("ttf") or the cut ones ("web")."""
    entry = fonts()[font]
    version, suffix = entry["version"], "-web" if kind == "web" else ""
    path = os.path.join(WEB, "cache", f"{font}-{version}{suffix}.zip")
    if not os.path.exists(path):
        with urllib.request.urlopen(f"{RELEASE}/{font}-v{version}/{font}{suffix}.zip", timeout=60) as response:
            data = response.read()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as file:
            file.write(data)
    with open(path, "rb") as file:
        data = file.read()
    if hashlib.sha256(data).hexdigest() != entry[kind]:
        raise SystemExit(f"{path} is not the file that fonts.json names")
    return zipfile.ZipFile(io.BytesIO(data))


def main():
    shutil.rmtree(PUBLIC, ignore_errors=True)
    shutil.copytree(os.path.join(WEB, "site"), PUBLIC)
    for font in fonts():
        with release(font, "web") as archive:
            archive.extractall(PUBLIC)
            print(f"{font}: {len(archive.namelist())} files")
        for name in EARLIER:
            shutil.copyfile(os.path.join(PUBLIC, font, sheet(font)), os.path.join(PUBLIC, font, name))


if __name__ == "__main__":
    main()
