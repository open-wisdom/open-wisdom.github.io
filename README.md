The Open Wisdom site, served at https://open-wisdom.github.io.

The words live in [open-wisdom/seeds](https://github.com/open-wisdom/seeds). Edit them there: every push to seeds rebuilds this site within a minute or two, and it also rebuilds daily.

- `build.py` turns each seeds markdown file into a page.
- `template.html` and `assets/site.css` shape every page, on top of `assets/house-style.css`.
- `site.toml` holds the words around the seeds: navigation, section blurbs, footer.
- `assets/moon/` holds one favicon per lunar day; `assets/moon.js` shows tonight's moon.

Preview locally, with seeds cloned beside this repository:

```bash
uv run --no-project --with-requirements requirements.txt python build.py --seeds ../seeds --out _site
```

```bash
python3 -m http.server 8803 -d _site
```
