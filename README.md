# Edouard Ransome Agbor

Personal site: https://aer220.github.io/

Static HTML and CSS. There is no build step and no JavaScript. Open `index.html` in a browser.

`assets/edouard-ransome-agbor.jpg` is the GitHub avatar, used until Ed replaces it. Keep the filename.

LinkedIn is not on the page yet. Search the HTML for `TODO`.

`.nojekyll` tells GitHub Pages to serve these files as written.

## Check

```bash
python3 tests/check_site.py
```

The script rejects em dashes and en dashes, parses the JSON-LD, checks that local files exist, checks external links against the allowed list, and checks that the page text is in the HTML.
