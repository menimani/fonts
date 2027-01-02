// Checks who may use the font files: node scripts/check-worker.mjs
import assert from "node:assert/strict";
import worker, { allowed } from "../worker.mjs";

for (const origin of ["https://menimani.jp", "https://design.menimani.jp", "https://a.b.menimani.jp", "http://localhost:5173", "https://localhost", "http://127.0.0.1:3000"]) assert.equal(allowed(origin), true, origin);
for (const origin of ["null", "", "https://example.com", "https://notmenimani.jp", "https://menimani.jp.example.com", "http://menimani.jp", "https://localhost.example.com"]) assert.equal(allowed(origin), false, origin);

const env = { ASSETS: { fetch: async (request) => new Response("font", { status: request.url.endsWith("missing") ? 404 : 200, headers: { "Cache-Control": "public, max-age=0" } }) } };
const ask = (path, origin) => worker.fetch(new Request(`https://fonts.menimani.jp/files/${path}`, { headers: origin ? { Origin: origin } : {} }), env);

const own = await ask("a", "https://design.menimani.jp");
assert.equal(own.status, 200);
assert.equal(own.headers.get("Access-Control-Allow-Origin"), "https://design.menimani.jp");
assert.match(own.headers.get("Cache-Control"), /immutable/);
assert.equal(own.headers.get("Vary"), "Origin");

const other = await ask("a", "https://example.com");
assert.equal(other.status, 403);
assert.equal(other.headers.get("Access-Control-Allow-Origin"), null);

const page = await ask("a");
assert.equal(page.status, 200);
assert.equal(page.headers.get("Access-Control-Allow-Origin"), null);

const missing = await ask("missing", "https://menimani.jp");
assert.equal(missing.status, 404);
assert.doesNotMatch(missing.headers.get("Cache-Control"), /immutable/);
console.log("ok");
