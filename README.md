# 2dc5.com

The 2dc5.com website. A single static page in `site/`, served by Cloudflare Pages (project `2dc5-com`) behind the
`2dc5.com` Cloudflare zone. Managed by M12N Control; the connected services are listed in
[`docs/projects/2dc5.md`](https://github.com/m12n-org/control.m12n.org/blob/main/docs/projects/2dc5.md) in that repository.

| What | Where |
| --- | --- |
| Pages | `site/index.html`, `site/404.html`, `site/style.css`, `site/favicon.svg`, `site/robots.txt` |
| Headers | `site/_headers` (Content-Security-Policy, nosniff, referrer and permissions policies) |
| Check | `python3 -I scripts/check-site.py` (also the `Verify site files` workflow) |
| Deploy | `.github/workflows/deploy.yml`: a push to `main` that changes `site/` uploads it with Wrangler |

Preview locally with any static server, for example `python3 -m http.server --directory site 8000`.
