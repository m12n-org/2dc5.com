# Agent instructions

This repository holds the 2dc5.com website: a static page in `site/`, published to the `2dc5-com` Cloudflare Pages
project by `.github/workflows/deploy.yml`. It is managed by M12N Control (`m12n-org/control.m12n.org`): read its
`docs/standards.md` before changing anything, and its `docs/projects/2dc5.md` for the connected services.

- Work on `main`; the pull-request flow of Control applies to pull requests here.
- `site/` and the deploy workflow are what goes live. Plain HTML and CSS, no build step and no application code. When the
  site needs a server, a database or forms, it moves to a Control workload; do not grow this one into an app.
- Run `python3 -I scripts/check-site.py` before pushing. The `Verify site files` workflow runs it on every push and pull request.
- A push to `main` that changes `site/` goes live in a minute or two. Check `https://2dc5.com/` after every change.
- Traffic: the Umami tracker is one deferred script from `https://analytics.m12n.org`, and `_headers` allows exactly that origin.
  Do not add other third-party scripts, and do not add an inline script (the Content-Security-Policy blocks it).
- Never print or commit a token. The Cloudflare token is an Actions secret and the account id an Actions variable.
