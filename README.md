# KeenWiki

## ESP32 text edition

`build.py` downloads 15 random Russian Wikipedia articles and generates a
lightweight UTF-8 site in `site/`. Article text is limited to 8,000 characters
and each generated article page is capped at 18 KiB.

The `Build and deploy text Wikipedia` workflow runs hourly and can also be
started manually from the Actions tab. To publish it, set **Settings → Pages
→ Build and deployment → Source** to **GitHub Actions**.

To build locally, run:

```sh
python build.py
```