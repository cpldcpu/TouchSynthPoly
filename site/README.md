# Website

`index.html` is the project page (video, recordings, how it works, boards, bring-up, documents); `img/` holds its
own images. The recordings, figures, report and schematics stay in `docs/`: `build.py` collects everything the page
links to into `_site/` (not in git).

    python site/build.py        # -> site/_site/, open site/_site/index.html to preview

`video/synthpop_8cards_web.mp4` is the web copy of the video (720p, 25 MB) and is committed; the full-size
recordings stay in `docs/video/`, which is kept out of git.

Deployment: `.github/workflows/pages.yml` builds `_site/` and publishes it with GitHub Pages on every push to
`master` that touches the site or its sources (Settings → Pages → Source: GitHub Actions). Any static host works
too: upload the contents of `_site/`.
