# Tautisää – disease weather for Finland

**This is a draft. It has not been announced, and its rules and wording may still change.**

A page that shows the infectious-disease situation in Finland the way a weather page shows weather: the level now and its direction, for the whole country and 23 areas. It gives no forecast, and it is not a service of the Finnish Institute for Health and Welfare (THL).

- `site/` – the page: plain HTML, CSS and JavaScript, in Finnish and English
- `pipeline/` – fetches the figures twice a day and writes the files in `site/data/`
- `tests/` – `python -m unittest discover -s tests`; the tests of the page need Playwright and are skipped without it
- `DESIGN.md` – the rules in words, the sources and the form of the data files

The figures come from THL's open data (CC BY 4.0) and from ArcDia's weekly chart of quick tests. The weather icons are from Yr; see `site/icons/CREDITS.txt`.
