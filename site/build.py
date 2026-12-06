#!/usr/bin/env python3
"""Assemble the website into site/_site/ (for a local preview and for deployment).

    python site/build.py            # then open site/_site/index.html

Every relative link and media path in index.html (src=, href=, poster=, and the 'audio/...' strings in the
script) is resolved first in site/, then in docs/, and copied to the same path under _site/. So the page can
use the recordings, figures, report and schematics where they live in docs/ without a second copy in git.
A file that is found nowhere is reported; the video (docs/video/, kept out of git) is optional.
"""
import os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "_site")
SEARCH = [HERE, os.path.join(ROOT, "docs")]
OPTIONAL = ("video/",)


def refs(html):
    found = set(re.findall(r'(?:src|href|poster)="([^"#:?]+)"', html))
    found |= set(re.findall(r"A\+'([^']+)'", html))            # player paths, relative to A='audio/'
    found = {("audio/" + r) if not r.startswith(("audio/", "img/", "figures/", "report/", "schematics/", "video/"))
             and r.endswith(".mp3") else r for r in found}
    return sorted(r for r in found if not r.startswith(("/", "data")) and "." in os.path.basename(r))


def main():
    html = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copy2(os.path.join(HERE, "index.html"), OUT)
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    missing, total = [], 0
    for r in refs(html):
        src = next((os.path.join(d, r) for d in SEARCH if os.path.isfile(os.path.join(d, r))), None)
        if not src:
            missing.append(r)
            continue
        dst = os.path.join(OUT, r)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        total += os.path.getsize(dst)
    print(f"site/_site: {total / 1e6:.1f} MB")
    hard = [m for m in missing if not m.startswith(OPTIONAL)]
    for m in missing:
        print(("  missing (optional): " if m not in hard else "  MISSING: ") + m)
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
