// Runs with `node --test`: no network, no dependencies. The mail provider and the page assets are stand-ins.
import assert from "node:assert/strict";
import { test } from "node:test";
import { FILE_TYPES, MAX_FILE, PROBLEMS, compose, handle, validate } from "../src/quote.mjs";

const ORIGIN = "https://2dc5.com";
const ENV = (extra = {}) => ({
  RESEND_API_KEY: "test-provider-key",
  ASSETS: { fetch: async () => new Response('<h1>Problem</h1><ul><!--problem--></ul>', { headers: { "Content-Security-Policy": "default-src 'none'", "Referrer-Policy": "strict-origin-when-cross-origin", "Permissions-Policy": "camera=()", "Cross-Origin-Opener-Policy": "same-origin", ETag: "abc" } }) },
  ...extra,
});
const GOOD = { name: "Jane Example", email: "jane@example.com", phone: "01234 567890", service: "decals", quantity: "50", size: "10 cm wide", material: "Matt black vinyl", needed_by: "End of January", details: "Fifty vinyl decals of our logo for van windows." };

function form(fields = GOOD, file) {
  const data = new FormData();
  for (const [key, value] of Object.entries(fields)) data.set(key, value);
  if (file) data.set("artwork", file);
  return data;
}
const post = (data, headers = {}) => new Request(ORIGIN + "/api/quote", { method: "POST", body: data, headers: { Origin: ORIGIN, "Sec-Fetch-Site": "same-origin", ...headers } });
function provider(reply = () => new Response(JSON.stringify({ id: "msg_1" }), { status: 200 })) {
  const calls = [];
  return { calls, fetch: async (url, init) => { calls.push({ url, init, body: JSON.parse(init.body) }); return reply(); } };
}
const location = (r) => r.headers.get("Location");

test("a good submission sends one email to quotes@2dc5.com and redirects to the thank-you page", async () => {
  const mail = provider();
  const response = await handle(post(form()), ENV(), { fetch: mail.fetch });
  assert.equal(response.status, 303);
  assert.equal(location(response), "/quote/sent/");
  assert.equal(mail.calls.length, 1);
  const { url, init, body } = mail.calls[0];
  assert.equal(url, "https://api.resend.com/emails");
  assert.equal(init.headers.Authorization, "Bearer test-provider-key");
  assert.deepEqual(body.to, ["quotes@2dc5.com"]);
  assert.equal(body.from, "2DC5 website <website@2dc5.com>");
  assert.equal(body.reply_to, "jane@example.com");
  assert.equal(body.subject, "Quote request: Decals and stickers, from Jane Example");
  for (const expected of ["Name: Jane Example", "Email: jane@example.com", "Phone: 01234 567890", "Service: Decals and stickers", "Quantity: 50", "Size: 10 cm wide", "Material: Matt black vinyl", "Needed by: End of January", "Artwork: none attached", "Fifty vinyl decals"]) {
    assert.ok(body.text.includes(expected), `the email says ${expected}`);
  }
  assert.equal(body.attachments, undefined);
});

test("the same submission twice carries the same idempotency key, a different one a different key", async () => {
  const keys = [];
  for (const details of ["Fifty vinyl decals of our logo.", "Fifty vinyl decals of our logo.", "A hundred stencils for a shop floor."]) {
    const mail = provider();
    await handle(post(form({ ...GOOD, details })), ENV(), { fetch: mail.fetch });
    keys.push(mail.calls[0].init.headers["Idempotency-Key"]);
  }
  assert.equal(keys[0], keys[1]);
  assert.notEqual(keys[0], keys[2]);
  assert.match(keys[0], /^quote\/[0-9a-f]{48}$/);
});

test("optional fields may be empty", async () => {
  const mail = provider();
  const response = await handle(post(form({ name: "Sam", email: "sam@example.com", service: "other", details: "Something unusual, please call." })), ENV(), { fetch: mail.fetch });
  assert.equal(response.status, 303);
  assert.ok(!mail.calls[0].body.text.includes("Phone:"));
});

test("an artwork file is attached with a clean name; an empty file input attaches nothing", async () => {
  const bytes = new Uint8Array([60, 115, 118, 103, 62, 0, 255, 10]);
  const mail = provider();
  const response = await handle(post(form(GOOD, new File([bytes], "../My Logo (final)!.SVG", { type: "image/svg+xml" }))), ENV(), { fetch: mail.fetch });
  assert.equal(response.status, 303);
  const [attachment] = mail.calls[0].body.attachments;
  assert.equal(attachment.filename, "My Logo _final_.svg");
  assert.deepEqual([...Buffer.from(attachment.content, "base64")], [...bytes]);
  assert.ok(mail.calls[0].body.text.includes("Artwork: My Logo _final_.svg (attached, 1 KB)"));

  const none = provider();
  await handle(post(form(GOOD, new File([], "", { type: "application/octet-stream" }))), ENV(), { fetch: none.fetch });
  assert.equal(none.calls[0].body.attachments, undefined);
});

for (const [why, request] of [
  ["another site's origin", () => post(form(), { Origin: "https://evil.example" })],
  ["no origin and no fetch metadata", () => new Request(ORIGIN + "/api/quote", { method: "POST", body: form() })],
  ["a cross-site fetch", () => post(form(), { "Sec-Fetch-Site": "cross-site" })],
]) {
  test(`a post with ${why} is refused and nothing is sent`, async () => {
    const mail = provider();
    const response = await handle(request(), ENV(), { fetch: mail.fetch });
    assert.equal(response.status, 403);
    assert.equal(mail.calls.length, 0);
  });
}

test("a browser that sends no Origin but says same-origin is accepted; www is an allowed origin", async () => {
  const mail = provider();
  const noOrigin = new Request(ORIGIN + "/api/quote", { method: "POST", body: form(), headers: { "Sec-Fetch-Site": "same-origin" } });
  assert.equal((await handle(noOrigin, ENV(), { fetch: mail.fetch })).status, 303);
  assert.equal((await handle(post(form(), { Origin: "https://www.2dc5.com" }), ENV(), { fetch: mail.fetch })).status, 303);
});

test("only POST is accepted", async () => {
  const response = await handle(new Request(ORIGIN + "/api/quote"), ENV(), {});
  assert.equal(response.status, 405);
  assert.equal(response.headers.get("Allow"), "POST");
});

test("a filled honeypot looks like success to the sender and sends nothing", async () => {
  const mail = provider();
  const response = await handle(post(form({ ...GOOD, contact_me_by_fax_only: "yes" })), ENV(), { fetch: mail.fetch });
  assert.equal(response.status, 303);
  assert.equal(location(response), "/quote/sent/");
  assert.equal(mail.calls.length, 0);
});

const REFUSED = [
  ["no name", { name: "" }, "name"],
  ["a name on two lines", { name: "Jane\nBcc: someone@example.com" }, "name"],
  ["a name with a control character", { name: "Jane\u0000" }, "name"],
  ["no email", { email: "" }, "email"],
  ["an email without a domain", { email: "jane@" }, "email"],
  ["two emails", { email: "a@example.com, b@example.com" }, "email"],
  ["an email with a line break", { email: "jane@example.com\nBcc: x@example.com" }, "email"],
  ["a service that is not in the list", { service: "free-money" }, "service"],
  ["no service", { service: "" }, "service"],
  ["details that are too short", { details: "Hi" }, "details"],
  ["details that are too long", { details: "x".repeat(3001) }, "details"],
  ["a phone number that is too long", { phone: "1".repeat(41) }, "phone"],
  ["a size on two lines", { size: "10 cm\n20 cm" }, "size"],
  ["more than three links", { details: "see http://a.example http://b.example https://c.example https://d.example please" }, "links"],
];
for (const [why, change, key] of REFUSED) {
  test(`${why} is refused with a fixed message, and nothing is sent`, async () => {
    const mail = provider();
    const response = await handle(post(form({ ...GOOD, ...change })), ENV(), { fetch: mail.fetch });
    assert.equal(response.status, 422);
    assert.equal(mail.calls.length, 0);
    const page = await response.text();
    assert.ok(page.includes(PROBLEMS[key].replace(/'/g, "&#39;")), `the page says: ${PROBLEMS[key]}`);
    assert.ok(!page.includes("<!--problem-->"), "the placeholder is replaced");
    assert.equal(response.headers.get("Content-Security-Policy"), "default-src 'none'");
    assert.equal(response.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin");
    assert.equal(response.headers.get("Permissions-Policy"), "camera=()");
    assert.equal(response.headers.get("Cross-Origin-Opener-Policy"), "same-origin");
    assert.equal(response.headers.get("ETag"), null, "headers of the static file that do not apply to a generated page are left behind");
    assert.equal(response.headers.get("Cache-Control"), "no-store");
  });
}

test("the refusal page never repeats what was typed", async () => {
  const response = await handle(post(form({ ...GOOD, name: "<script>alert(1)</script>", email: "not an email" })), ENV(), { fetch: provider().fetch });
  const page = await response.text();
  assert.ok(!page.includes("script") && !page.includes("alert"));
});

test("artwork of a type that is not accepted, or over 5 MB, is refused", async () => {
  const mail = provider();
  const exe = await handle(post(form(GOOD, new File([new Uint8Array(10)], "virus.exe"))), ENV(), { fetch: mail.fetch });
  assert.equal(exe.status, 422);
  assert.ok((await exe.text()).includes("The artwork file must be one of"));
  const huge = await handle(post(form(GOOD, new File([new Uint8Array(MAX_FILE + 1)], "big.png"))), ENV(), { fetch: mail.fetch });
  assert.equal(huge.status, 422);
  assert.ok((await huge.text()).includes("5 MB or smaller"));
  assert.equal(mail.calls.length, 0);
  assert.deepEqual(FILE_TYPES, ["svg", "pdf", "png", "jpg", "jpeg", "dxf", "ai", "eps"]);
});

test("a request declared larger than the limit is refused before it is read", async () => {
  const request = post(form(), { "Content-Length": String(MAX_FILE + 300 * 1024) });
  const response = await handle(request, ENV(), { fetch: provider().fetch });
  assert.equal(response.status, 413);
});

test("a body that is not a form is refused", async () => {
  const request = new Request(ORIGIN + "/api/quote", { method: "POST", body: "{}", headers: { Origin: ORIGIN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/json" } });
  assert.equal((await handle(request, ENV(), { fetch: provider().fetch })).status, 415);
});

test("a provider failure, a thrown error and a missing key give a retry page that says nothing about the provider", async () => {
  const noisy = () => new Response(JSON.stringify({ name: "validation_error", message: "secret provider detail test-provider-key" }), { status: 500 });
  const failed = await handle(post(form()), ENV(), { fetch: provider(noisy).fetch });
  assert.equal(failed.status, 502);
  const page = await failed.text();
  assert.ok(page.includes("could not send your request") && !page.includes("secret provider detail") && !page.includes("test-provider-key"));

  const thrown = await handle(post(form()), ENV(), { fetch: async () => { throw new TypeError("network down"); } });
  assert.equal(thrown.status, 502);

  const unconfigured = await handle(post(form()), ENV({ RESEND_API_KEY: undefined }), { fetch: provider().fetch });
  assert.equal(unconfigured.status, 503);
});

test("a provider that answers 200 without an id is not a success", async () => {
  const response = await handle(post(form()), ENV(), { fetch: provider(() => new Response("{}", { status: 200 })).fetch });
  assert.equal(response.status, 502);
});

test("a double click, answered 409 concurrent by the provider, still shows the thank-you page", async () => {
  const concurrent = () => new Response(JSON.stringify({ name: "concurrent_idempotent_requests" }), { status: 409 });
  const response = await handle(post(form()), ENV(), { fetch: provider(concurrent).fetch });
  assert.equal(response.status, 303);
});

test("the sixth post from one address in a window is turned away; other addresses are not", async () => {
  const store = new Map();
  const cache = { match: async (key) => store.get(key), put: async (key, value) => void store.set(key, value) };
  const mail = provider();
  const as = (ip) => post(form(), { "CF-Connecting-IP": ip });
  for (let i = 0; i < 5; i++) assert.equal((await handle(as("203.0.113.9"), ENV(), { fetch: mail.fetch, cache })).status, 303);
  const sixth = await handle(as("203.0.113.9"), ENV(), { fetch: mail.fetch, cache });
  assert.equal(sixth.status, 429);
  assert.equal(sixth.headers.get("Retry-After"), "600");
  assert.equal(mail.calls.length, 5);
  assert.equal((await handle(as("203.0.113.10"), ENV(), { fetch: mail.fetch, cache })).status, 303);
  assert.ok([...store.keys()].every((key) => !key.includes("203.0.113")), "no address is stored in the clear");
});

const shelf = () => {
  const store = new Map();
  return { match: async (key) => store.get(key), put: async (key, value) => void store.set(key, value) };
};
const from = (ip) => post(form(), { "CF-Connecting-IP": ip });

test("the limit holds for posts that arrive together, and an IPv6 /64 is one connection", async () => {
  const mail = provider();
  const deps = { fetch: mail.fetch, cache: shelf(), memory: new Map() };
  const statuses = await Promise.all(Array.from({ length: 8 }, async (_, i) => (await handle(from(`2001:db8:1:2::${i + 1}`), ENV(), deps)).status));
  assert.deepEqual(statuses.sort(), [303, 303, 303, 303, 303, 429, 429, 429]);
  assert.equal(mail.calls.length, 5);
  assert.equal((await handle(from("2001:0DB8:0001:0002:ffff::1"), ENV(), deps)).status, 429);
  assert.equal((await handle(from("2001:db8:1:3::1"), ENV(), deps)).status, 303);
});

test("everybody together can send only so many emails in an hour", async () => {
  const mail = provider();
  const deps = { fetch: mail.fetch, cache: shelf(), memory: new Map(), now: () => 0 };
  for (let i = 0; i < 30; i++) assert.equal((await handle(from(`203.0.113.${i}`), ENV(), deps)).status, 303);
  const next = await handle(from("198.51.100.1"), ENV(), deps);
  assert.equal(next.status, 429);
  assert.equal(next.headers.get("Retry-After"), "3600");
  assert.ok((await next.text()).includes("could not send your request"));
  assert.equal(mail.calls.length, 30);
  assert.equal((await handle(from("198.51.100.1"), ENV(), { ...deps, now: () => 3_600_000 })).status, 303);
});

test("the form is taken at the site's own address, not at a pages.dev one", async () => {
  for (const host of ["2dc5-com.pages.dev", "abc123.2dc5-com.pages.dev"]) {
    const mail = provider();
    const request = new Request(`https://${host}/api/quote`, { method: "POST", body: form(), headers: { Origin: ORIGIN, "Sec-Fetch-Site": "same-origin" } });
    assert.equal((await handle(request, ENV(), { fetch: mail.fetch })).status, 403);
    assert.equal(mail.calls.length, 0);
  }
});

test("a missing page asset falls back to a plain refusal page", async () => {
  const response = await handle(post(form({ ...GOOD, name: "" })), { RESEND_API_KEY: "k", ASSETS: { fetch: async () => { throw new Error("no assets"); } } }, { fetch: provider().fetch });
  assert.equal(response.status, 422);
  assert.ok((await response.text()).includes("mailto:quotes@2dc5.com"));
});

test("compose leaves out empty optional lines and keeps the visitor's text whole", () => {
  const { subject, text } = compose({ name: "Jane", email: "jane@example.com", phone: "", service: "signage", quantity: "", size: "", material: "", neededBy: "", details: "Line one\nLine two" }, null);
  assert.equal(subject, "Quote request: Custom signage, from Jane");
  assert.ok(!text.includes("Phone:") && !text.includes("Quantity:"));
  assert.ok(text.includes("What they need:\nLine one\nLine two"));
});

test("validate accepts a full set of fields and normalises line endings", async () => {
  const checked = await validate(form({ ...GOOD, details: "One\r\nTwo\rThree  " }));
  assert.equal(checked.problems, undefined);
  assert.equal(checked.value.details, "One\nTwo\nThree");
});
