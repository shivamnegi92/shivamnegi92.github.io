# shivamnegi92.github.io

Personal site of Shivam Negi: https://shivamnegi92.github.io

One static page (`index.html` + `css/site.css` + `js/site.js`), with no build step and no dependencies.
Light and dark themes. It prints cleanly as a one-file CV. Every citation on the page comes from
`citations.bib` (the single source of truth behind the "Copy BibTeX" buttons).

Rule: every claim on the page must be backed by a public link or document. No unverified or confidential figures.

## Home page quality gate

```bash
python3 -m unittest discover -s tests -v                 # structure, a11y basics, links, banned terms, file sizes
python3 -m http.server 8792 --bind 127.0.0.1 &
python3 tests/browser_check.py http://127.0.0.1:8792/     # filters, BibTeX copy, theme, mobile, console errors
```

## Writing (guides and book reviews)

Articles live as Markdown-lite sources in `articles/*.md` and are rendered to
static pages under `writing/` by a stdlib-only builder:

```bash
python3 tools/build_articles.py          # rebuild writing/
python3 tools/build_articles.py --check  # validate sources and cover files
```

Diagrams are written inline as text blocks (`:::flow`, `:::layers`, `:::compare`,
`:::loop`, `:::seq`, `:::quadrant`, `:::tree`, `:::bars`) and rendered to
accessible, theme-aware SVG by `tools/diagrams.py`. Book covers are in
`img/books/` (see the README there).

Quality gate: `python3 tools/lint_articles.py` must pass before publishing
(structure, metadata, parseable code, diagram syntax, no unsourced numbers,
internal links). The editorial history is in `editorial/REVIEW_LOG.md`.
