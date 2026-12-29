// The quote form's server side: checks a submission, composes one email and sends it through Resend.
// No database: the email to quotes@2dc5.com is the record. `handle` takes its dependencies (fetch, cache, clock) so
// test/quote.test.mjs runs it without a network; functions/api/quote.js wires the real ones.
//
// The only secret is RESEND_API_KEY, a Pages production secret: a Resend key that can only send from 2dc5.com. Addresses
// are constants here, so changing where quotes go is a commit, not a dashboard edit.

export const ORIGINS = ["https://2dc5.com", "https://www.2dc5.com"];
export const TO = "quotes@2dc5.com";
export const FROM = "2DC5 website <website@2dc5.com>";
export const SERVICES = {
  signage: "Custom signage",
  lettering: "Vinyl lettering",
  decals: "Decals and stickers",
  stencils: "Stencils",
  gifts: "Personalised gifts",
  business: "Work for a business",
  other: "Something else",
};
export const FILE_TYPES = ["svg", "pdf", "png", "jpg", "jpeg", "dxf", "ai", "eps"];
export const MAX_FILE = 5 * 1024 * 1024;
const MAX_BODY = MAX_FILE + 256 * 1024; // the file, the text fields and the multipart framing
const RATE_LIMIT = 5; // submissions per address per window, per Cloudflare data centre
const RATE_WINDOW = 600;
const ALL_LIMIT = 30; // emails per hour from everybody together, per data centre: far above what arrives, far below a full inbox
const LIMITS = { name: 100, email: 254, phone: 40, quantity: 40, size: 100, material: 100, neededBy: 60 };
const DETAILS_MIN = 10;
const DETAILS_MAX = 3000;
const ADDRESS = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$/;
const ONE_LINE = /[\u0000-\u001f\u007f\u2028\u2029]/;
const TEXT = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/;

const enc = new TextEncoder();
const hex = (bytes) => [...new Uint8Array(bytes)].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha256 = async (data) => hex(await crypto.subtle.digest("SHA-256", typeof data === "string" ? enc.encode(data) : data));
const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function toBase64(bytes) {
  let out = "";
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}

/** The fixed text for each way a submission can be refused. Nothing the visitor typed is ever repeated back. */
export const PROBLEMS = {
  name: "Enter your name (up to 100 characters, on one line).",
  email: "Enter an email address we can reply to, such as name@example.com.",
  phone: "The phone number should be at most 40 characters, on one line.",
  service: "Choose what you need from the list.",
  quantity: "The quantity should be at most 40 characters, on one line.",
  size: "The size should be at most 100 characters, on one line.",
  material: "The material should be at most 100 characters, on one line.",
  neededBy: "The date you need it by should be at most 60 characters, on one line.",
  details: `Tell us what you need in ${DETAILS_MIN} to ${DETAILS_MAX} characters.`,
  links: "Please remove most of the links from the details: three at most.",
  fileType: `The artwork file must be one of: ${FILE_TYPES.map((t) => t.toUpperCase()).join(", ")}.`,
  fileSize: "The artwork file must be 5 MB or smaller.",
  tooLarge: "That request is too large to send. The artwork file must be 5 MB or smaller.",
  form: "Use the quote form on this site to send a request.",
  busy: "There have been several requests from your connection. Wait a few minutes and try again, or email us.",
  unavailable: "The form could not send your request just now. Please try again in a few minutes, or email us.",
};

const text = (data, key) => {
  const value = data.get(key);
  return typeof value === "string" ? value : "";
};

/** Checks the fields. Returns { value, file } when they are fine, or { problems }: keys of PROBLEMS, one per fault. */
export async function validate(data) {
  const problems = [];
  const value = {};
  for (const [key, limit] of Object.entries(LIMITS)) {
    const raw = text(data, key === "neededBy" ? "needed_by" : key).trim();
    const required = key === "name" || key === "email";
    if ((required && !raw) || raw.length > limit || ONE_LINE.test(raw)) problems.push(key);
    value[key] = raw;
  }
  if (value.email && !problems.includes("email") && (!ADDRESS.test(value.email) || value.email.split("@")[0].length > 64)) problems.push("email");
  value.service = text(data, "service");
  if (!Object.hasOwn(SERVICES, value.service)) problems.push("service");
  value.details = text(data, "details").replace(/\r\n?/g, "\n").trim();
  if (value.details.length < DETAILS_MIN || value.details.length > DETAILS_MAX || TEXT.test(value.details)) problems.push("details");
  else if ((value.details.match(/https?:\/\//gi) || []).length > 3) problems.push("links");

  let file = null;
  const upload = data.get("artwork");
  if (upload && typeof upload === "object" && typeof upload.arrayBuffer === "function" && upload.size > 0) {
    const extension = (/\.([A-Za-z0-9]{2,4})$/.exec(upload.name || "") || [])[1]?.toLowerCase();
    if (!FILE_TYPES.includes(extension)) problems.push("fileType");
    else if (upload.size > MAX_FILE) problems.push("fileSize");
    else {
      const stem = String(upload.name).slice(0, -(extension.length + 1)).replace(/[^A-Za-z0-9._ -]+/g, "_").replace(/^[._ -]+/, "").slice(0, 80) || "artwork";
      file = { filename: `${stem}.${extension}`, bytes: new Uint8Array(await upload.arrayBuffer()) };
    }
  }
  return problems.length ? { problems: [...new Set(problems)] } : { value, file };
}

const kilobytes = (n) => (n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`);

/** The email: a subject and a plain-text body. No time in it, so an identical resubmission is an identical message. */
export function compose(value, file) {
  const label = SERVICES[value.service];
  const line = (name, text) => (text ? `${name}: ${text}` : null);
  const body = [
    "New quote request from the 2DC5 website.",
    "",
    line("Name", value.name),
    line("Email", `${value.email} (typed by the visitor, not verified)`),
    line("Phone", value.phone),
    line("Service", label),
    line("Quantity", value.quantity),
    line("Size", value.size),
    line("Material", value.material),
    line("Needed by", value.neededBy),
    `Artwork: ${file ? `${file.filename} (attached, ${kilobytes(file.bytes.length)})` : "none attached"}`,
    "",
    "What they need:",
    value.details,
    "",
    "--",
    "Reply to this email to answer the visitor: the reply goes to the address they typed. Sent by the form at https://2dc5.com/quote/.",
  ];
  return { subject: `Quote request: ${label}, from ${value.name}`, text: body.filter((l) => l !== null).join("\n") };
}

function headers(extra = {}) {
  return { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", ...extra };
}

// The page's own security headers (from site/_headers), which a Function's response does not get by itself.
const KEEP_HEADERS = ["content-security-policy", "referrer-policy", "permissions-policy", "cross-origin-opener-policy"];

const FALLBACK_PAGE = (items) =>
  `<!doctype html><html lang="en-GB"><meta charset="utf-8"><title>We could not send that</title><h1>We could not send that</h1><ul>${items}</ul><p>Email <a href="mailto:${TO}">${TO}</a> or go back to the <a href="/quote/">quote form</a>.</p></html>`;

/** The refusal page: the site's own /quote/problem/ page with the messages put in, so it has the same header, footer and policy. */
async function refuse(request, assets, status, keys, extra = {}) {
  const items = keys.map((key) => `<li>${escapeHtml(PROBLEMS[key] || key)}</li>`).join("");
  let html = FALLBACK_PAGE(items);
  const out = new Headers(headers({ "Content-Type": "text/html; charset=utf-8", ...extra }));
  try {
    const page = await assets?.fetch(new URL("/quote/problem/", request.url));
    if (page?.ok) {
      const source = await page.text();
      if (source.includes("<!--problem-->")) html = source.replace("<!--problem-->", items);
      for (const name of KEEP_HEADERS) {
        const value = page.headers.get(name);
        if (value) out.set(name, value);
      }
    }
  } catch {
    // the fallback page above is enough
  }
  return new Response(html, { status, headers: out });
}

const sent = () => new Response(null, { status: 303, headers: headers({ Location: "/quote/sent/" }) });

// This Worker's own count, beside the cache's, so that requests arriving together are all counted.
const counts = new Map();

/** An IPv6 connection holds a whole /64, so it is counted as one. */
function network(ip) {
  if (!ip.includes(":") || ip.includes(".")) return ip;
  const [head, tail] = ip.toLowerCase().split("::");
  const left = head ? head.split(":") : [];
  const right = tail ? tail.split(":") : [];
  const groups = tail === undefined ? left : [...left, ...Array(Math.max(8 - left.length - right.length, 0)).fill("0"), ...right];
  return groups.slice(0, 4).map((group) => parseInt(group, 16).toString(16)).join(":");
}

/** Counts one more under `name`, and answers whether that is one too many. */
async function over({ cache, memory = counts, now = Date.now }, name, limit, seconds) {
  if (!cache) return false;
  const key = `https://rate.2dc5.invalid/quote/${await sha256("quote-rate:" + name)}`;
  const held = Number((await cache.match(key))?.headers.get("x-count")) || 0;
  // Nothing is awaited between this read and the write, so no two requests take the same number.
  const mine = memory.get(key);
  const count = Math.max(held, mine?.until > now() ? mine.count : 0) + 1;
  if (count > limit) return true;
  if (memory.size >= 1000) memory.clear();
  memory.set(key, { count, until: now() + seconds * 1000 });
  await cache.put(key, new Response("", { headers: { "x-count": String(count), "Cache-Control": `max-age=${seconds}` } }));
  return false;
}

/** The request handler. Never returns what the visitor typed or what the mail provider said. */
export async function handle(request, env, deps = {}) {
  const send = deps.fetch || ((...args) => fetch(...args));
  const assets = env?.ASSETS;
  if (request.method !== "POST") {
    return new Response("Use the quote form at https://2dc5.com/quote/.", { status: 405, headers: headers({ Allow: "POST", "Content-Type": "text/plain; charset=utf-8" }) });
  }
  // Same-origin form posts only: no CORS, and nothing from another site can make a visitor's browser submit one here.
  // A browser that sends no Origin on a same-origin post is judged by Fetch Metadata instead.
  const origin = request.headers.get("Origin");
  const site = request.headers.get("Sec-Fetch-Site");
  // The Pages project also answers at its pages.dev names, outside this zone. Quotes are taken at the site's own address only.
  const elsewhere = new URL(request.url).hostname.endsWith(".pages.dev");
  if (elsewhere || (origin ? !ORIGINS.includes(origin) || !["same-origin", null].includes(site) : site !== "same-origin")) {
    return refuse(request, assets, 403, ["form"]);
  }
  if (!env?.RESEND_API_KEY) return refuse(request, assets, 503, ["unavailable"]);
  const type = request.headers.get("Content-Type") || "";
  if (!/^(multipart\/form-data|application\/x-www-form-urlencoded)/i.test(type)) return refuse(request, assets, 415, ["form"]);
  if (Number(request.headers.get("Content-Length")) > MAX_BODY) return refuse(request, assets, 413, ["tooLarge"]);
  const ip = request.headers.get("CF-Connecting-IP");
  if (ip && (await over(deps, network(ip), RATE_LIMIT, RATE_WINDOW))) return refuse(request, assets, 429, ["busy"], { "Retry-After": String(RATE_WINDOW) });

  let data;
  try {
    data = await request.formData();
  } catch {
    return refuse(request, assets, 400, ["form"]);
  }
  // A person never sees this field. A bot that fills every field gets the same answer a person would, and nothing is sent.
  if (text(data, "contact_me_by_fax_only")) return sent();

  const checked = await validate(data);
  if (checked.problems) return refuse(request, assets, 422, checked.problems);

  const hour = Math.floor((deps.now || Date.now)() / 3_600_000);
  if (await over(deps, "all:" + hour, ALL_LIMIT, 3600)) return refuse(request, assets, 429, ["unavailable"], { "Retry-After": "3600" });

  const mail = compose(checked.value, checked.file);
  const attachments = checked.file ? [{ filename: checked.file.filename, content: toBase64(checked.file.bytes) }] : undefined;
  const key = "quote/" + (await sha256(JSON.stringify([mail.subject, mail.text, checked.value.email, checked.file ? await sha256(checked.file.bytes) : ""]))).slice(0, 48);
  try {
    const response = await send("https://api.resend.com/emails", {
      method: "POST",
      headers: { Authorization: "Bearer " + env.RESEND_API_KEY, "Content-Type": "application/json", "Idempotency-Key": key },
      body: JSON.stringify({
        from: FROM,
        to: [TO],
        reply_to: checked.value.email,
        subject: mail.subject,
        text: mail.text,
        attachments,
        tags: [{ name: "site", value: "2dc5-com" }, { name: "form", value: "quote" }],
      }),
    });
    let result = null;
    try {
      result = await response.json();
    } catch {
      // the provider's body is never passed on
    }
    if (response.ok && typeof result?.id === "string" && result.id) return sent();
    // The same submission is already being sent (a double click): the first request will deliver it.
    if (response.status === 409 && result?.name === "concurrent_idempotent_requests") return sent();
    console.error("quote email refused by the provider", response.status, typeof result?.name === "string" ? result.name : "");
  } catch (error) {
    console.error("quote email could not be sent", error instanceof Error ? error.name : "unknown");
  }
  return refuse(request, assets, 502, ["unavailable"]);
}
