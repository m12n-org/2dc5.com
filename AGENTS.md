# Agent instructions

This repository holds the 2dc5.com website: a static site in `site/`, published to the `2dc5-com` Cloudflare Pages
project by `.github/workflows/deploy.yml`. It is managed by M12N Control (`m12n-org/control.m12n.org`): read its
`docs/standards.md` before changing anything, and its `docs/projects/2dc5.md` for the connected services.

- Work on `main`; the pull-request flow of Control applies to pull requests here.
- `site/`, the quote form's Function (`functions/`, with its logic in `src/`) and the deploy workflow are what goes live. Plain HTML and CSS, no build step and no script in the browser. The one piece of server code is the stateless quote form (`/api/quote`: it checks a form and sends one email; it stores nothing). When the site needs a database, accounts, orders or another form that stores or acts on data, it moves to a Control workload; do not grow this one into an app.
- The design system is in `site/style.css` (colours, Montserrat, radii). Use its custom properties; do not add colours,
  fonts or inline styles (the Content-Security-Policy blocks inline styles and scripts).
- Product illustrations in `site/images/products/` are generated: change `scripts/product-art.py` and rerun it, then commit the SVGs. Photographs are the owner's example images; do not describe them as real customer work.
- Cloudflare and browsers keep a file for as long as its address stays the same (5 December 2026: a changed stylesheet kept being served from Cloudflare's cache and the live pages looked unstyled). So `style.css` is linked as `/style.css?v=<fingerprint>`: after editing it run `python3 -I scripts/check-site.py --stamp`, which rewrites the link on every page, and the check fails if you forget. Never overwrite a photograph, illustration or font in place; add a new file name. After a deploy, load the live page in a browser and compare it with the repository, not only the status code.
- Every page has the same `<header>` and `<footer>`. Change them on every page; the check fails when they differ.
- Run `python3 -I scripts/check-site.py` before pushing. It checks required files, page basics, links and assets that resolve,
  canonical addresses, the shared header and footer, the Content-Security-Policy and credential-shaped strings. The
  `Verify site files` workflow runs it on every push and pull request.
- A push to `main` that changes `site/` goes live in a minute or two. Check `https://2dc5.com/` after every change. To publish `main` without a change (after a Pages or zone setting, say), run `gh workflow run deploy.yml -R m12n-org/2dc5.com --ref main`; the run refuses any other branch and does the same checks as a push.
- Traffic: the Umami tracker is one deferred script from `https://analytics.m12n.org` on every page, and `_headers` allows exactly
  that origin. Do not add other third-party scripts or fonts.
- The quote form: the form posts to `functions/api/quote.js`, which calls `src/quote.mjs`; `node --test` runs its tests and `Verify site files` and the deploy run them. The check script ties a `<form>` to a Function that exists, to `form-action 'self'` in `_headers`, and to the one place the Function writes refusal reasons (`<!--problem-->` in `site/quote/problem/index.html`). The Function never repeats what a visitor typed and never passes on what the mail provider said. The recipient and sender are constants in `src/quote.mjs`; the only secret is the Pages production secret `RESEND_API_KEY` (send-only, limited to the `2dc5.com` Resend domain). Changing where quotes go is a commit.
- Cloudflare's Email Address Obfuscation is **off** for the zone (5 December 2026). On, it rewrote `quotes@2dc5.com` to "[email protected]" and added a script the Content-Security-Policy blocks, so the link was dead. The deploy checks the plain `mailto:` link is on the live quote page; if that fails, check the zone setting before touching the page.
- Never print or commit a token. The Cloudflare token is an Actions secret and the account id an Actions variable.
- The "coming soon" pages are placeholders. Replace one by writing the real page with the same header and footer; do not invent
  prices, addresses or contact details for it.
