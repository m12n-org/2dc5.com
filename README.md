# 2dc5.com

The 2dc5.com website: custom cut decals, lettering, stencils and bespoke parts. Plain static HTML and CSS in `site/`, served
by Cloudflare Pages (project `2dc5-com`) behind the `2dc5.com` Cloudflare zone. Managed by M12N Control; the connected
services are listed in
[`docs/projects/2dc5.md`](https://github.com/m12n-org/control.m12n.org/blob/main/docs/projects/2dc5.md) in that repository.

| What | Where |
| --- | --- |
| Home page | `site/index.html` (layout and copy from the owner's mock-up of 5 December 2026) |
| Other pages | `site/shop/`, `custom-cutting/`, `materials/`, `for-businesses/`, `quote/`, `signage/`, `search/`, `account/`, `cart/`: each a "coming soon" page for now, so every link works. `site/404.html` is the missing-page page |
| Design system | `site/style.css`: Navy `#0B1437`, Purple `#A020F0`, Violet `#C66BFF`, Lilac `#E7D4FF`, Cyan `#00C2FF`, Surface `#F5F7FB`, White; Montserrat; radius 8, 16 and 24 px |
| Photographs | `site/images/photos/*.webp`: the owner's example images (generated, fictional businesses and products), resized to 1000 px (800 px wide for the portrait ones) and 1536 px for the collages. The home page shows business and personal examples; the Shop, Custom Cutting, Materials, For Businesses and Signage pages each carry a few under the "coming soon" message. Always captioned "Example designs, shown for illustration" |
| Product illustrations | `site/images/products/*.svg`: lettering, decal, stencil and mug, drawn in code with lighting, depth and cast shadows by `scripts/product-art.py` (run it with `uv run --with fonttools --with brotli python3 -I scripts/product-art.py`; edit the script, not the SVGs) |
| Logo and icons | `site/images/logo.webp` (on white), `logo-clear.webp` (transparent), `og.png` (social preview), `site/icon-192.png`, `apple-touch-icon.png`, `favicon.ico` |
| Font | `site/fonts/montserrat-latin-wght-normal.woff2`, Montserrat variable (SIL OFL 1.1, `site/fonts/OFL.txt`), self-hosted so the page loads nothing from a third party |
| Headers | `site/_headers` (Content-Security-Policy, nosniff, referrer and permissions policies, cache lifetimes) |
| Check | `python3 -I scripts/check-site.py` (also the `Verify site files` workflow); `--stamp` rewrites the `?v=` fingerprint on the stylesheet link after `style.css` changes |
| Deploy | `.github/workflows/deploy.yml`: a push to `main` that changes `site/` uploads it with Wrangler |

Preview locally with any static server, for example `python3 -m http.server --directory site 8000` (it does not apply `_headers`).
