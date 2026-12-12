# 2dc5.com

The 2dc5.com website: custom cut decals, lettering, stencils and bespoke parts. Plain static HTML and CSS in `site/` and one small Pages Function (the quote form), served
by Cloudflare Pages (project `2dc5-com`) behind the `2dc5.com` Cloudflare zone. Managed by M12N Control; the connected
services are listed in
[`docs/projects/2dc5.md`](https://github.com/m12n-org/control.m12n.org/blob/main/docs/projects/2dc5.md) in that repository.

| What | Where |
| --- | --- |
| Home page | `site/index.html` (layout and copy from the owner's mock-up of 5 December 2026) |
| Other pages | `site/shop/`, `custom-cutting/`, `materials/`, `for-businesses/`, `signage/`, `search/`, `account/`, `cart/`: each a "coming soon" page for now, so every link works. `quote/` is the quote form, with `quote/sent/` (the thank-you page) and `quote/problem/` (the page the Function fills in when it refuses a request) `site/404.html` is the missing-page page |
| Design system | `site/style.css`: Navy `#0B1437`, Purple `#A020F0`, Violet `#C66BFF`, Lilac `#E7D4FF`, Cyan `#00C2FF`, Surface `#F5F7FB`, White; Montserrat; radius 8, 16 and 24 px |
| Photographs | `site/images/photos/*.webp`: the owner's example images (generated, fictional businesses and products), resized to 1000 px (800 px wide for the portrait ones) and 1536 px for the collages. The home page shows business and personal examples; the Shop, Custom Cutting, Materials, For Businesses and Signage pages each carry a few under the "coming soon" message. Always captioned "Example designs, shown for illustration" |
| Product illustrations | `site/images/products/*.svg`: lettering, decal, stencil and mug, drawn in code with lighting, depth and cast shadows by `scripts/product-art.py` (run it with `uv run --with fonttools --with brotli python3 -I scripts/product-art.py`; edit the script, not the SVGs) |
| Logo and icons | `site/images/logo.webp` (on white), `logo-clear.webp` (transparent), `og.png` (social preview), `site/icon-192.png`, `apple-touch-icon.png`, `favicon.ico` |
| Font | `site/fonts/montserrat-latin-wght-normal.woff2`, Montserrat variable (SIL OFL 1.1, `site/fonts/OFL.txt`), self-hosted so the page loads nothing from a third party |
| Quote form | The form on `site/quote/index.html` posts to `functions/api/quote.js`, a Pages Function whose logic is in `src/quote.mjs` (checks the fields, sends one email through Resend to `quotes@2dc5.com`; no database). Tests: `node --test` (`test/quote.test.mjs`). The Resend key is the Pages production secret `RESEND_API_KEY`, a send-only key for the `2dc5.com` Resend domain; it is not in this repository (it is in Control's encrypted store as `RESEND_2DC5_API_KEY`) |
| Headers | `site/_headers` (Content-Security-Policy, nosniff, referrer and permissions policies, cache lifetimes) |
| Check | `python3 -I scripts/check-site.py` (also the `Verify site files` workflow); `--stamp` rewrites the `?v=` fingerprint on the stylesheet link after `style.css` changes |
| Deploy | `.github/workflows/deploy.yml`: a push to `main` that changes `site/`, `functions/` or `src/` runs the check and the tests, then uploads with Wrangler (which bundles `functions/`). To publish by hand, run it on `main`: `gh workflow run deploy.yml -R m12n-org/2dc5.com --ref main`, or Actions, Deploy to Cloudflare Pages, Run workflow; it refuses any other branch |

Preview the static pages with any static server, for example `python3 -m http.server --directory site 8000` (it does not apply `_headers` or run the Function). To run the Function too: `npx wrangler@4.148.0 pages dev site --binding RESEND_API_KEY=dummy`; a dummy key means the mail provider refuses, so nothing is sent, and the form's origin check refuses a post from `localhost` unless you send an `Origin: https://2dc5.com` header.
