// POST /api/quote: the quote form. The logic is in src/quote.mjs so tests can run it without Cloudflare.
import { handle } from "../../src/quote.mjs";

export const onRequest = ({ request, env }) => handle(request, env, { cache: globalThis.caches?.default });
