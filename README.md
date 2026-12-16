# bc4hstem.github.io

The Partytime ^s website (FTC #14169, Berkeley County Walker Bots 4-H STEM): https://bc4hstem.github.io

Plain GitHub Pages (Jekyll). No build tools: edit a file, open a pull request, and GitHub rebuilds the site when it merges to `main`.

## Common changes

| To... | Edit |
|---|---|
| Add a new season | `_data/seasons.yml`: add an entry at the top. For a season page, copy `seasons/2026-2027/` and set `page:` |
| Add this season's robots | `_data/robots.yml` |
| Add an alum (only with their OK) | `_data/alumni.yml` |
| Add a sponsor (only with their OK) | `_data/sponsors.yml`, logo in `assets/img/sponsors/` |
| Add outreach | `_data/outreach.yml` |
| Write a library article | copy a page in `library/`, change the front matter (`title`, `section`, `order`, `lede`) |

## Rules

- Students are minors: first names only, never a last name, school or email.
- Facts must be checkable (FTC records, our repos, the notebook). If unsure, write "Coming soon".
- Commit messages use the PARTY format, as in the season repo.

## Preview on your laptop (optional)

```sh
docker run --rm -v "$PWD":/srv/jekyll -p 4000:4000 jekyll/jekyll:4 jekyll serve
```

Then open http://localhost:4000.

## The notebook

`scripts/notebook_sync.py` turns the season repo's PARTY commits, and the ShopTalk build notes a mentor published (ShopTalk notebook → "Publish to website"), into `_data/notebook.json`, a page per day (`_notebook/`) and a page per robot mechanism (`_mechanisms/`). The **Notebook sync** action runs it every 4 hours (or run it from the Actions tab). It never overwrites a page that exists, so write the day's question, team, build notes and sign-off straight into `_notebook/YYYY-MM-DD.md`, and a mechanism's description into its `_mechanisms/` page.
