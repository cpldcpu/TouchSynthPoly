# Website

`index.html` is the project page (video, recordings, how it works, boards, bring-up, documents); `img/` holds its
own images. The recordings, figures, report and schematics stay in `docs/`: `build.py` collects everything the page
links to into `_site/` (not in git).

    python site/build.py        # -> site/_site/, open site/_site/index.html to preview

The video is taken from `docs/video/synthpop_8cards_web.mp4` if it is there; that folder is kept out of git, so a
build without it shows the poster image and a note instead.

Deployment: `.github/workflows/pages.yml` builds `_site/` and publishes it with GitHub Pages on every push to
`master` that touches the site or its sources (Settings → Pages → Source: GitHub Actions). Any static host works
too: upload the contents of `_site/`.
