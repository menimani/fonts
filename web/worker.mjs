// Hands the font files to the allowed sites only. A browser asks with the address of the
// page in Origin, and uses a font from another address only if the answer names that page.

// The sites that may use the fonts, each with everything below it.
const SITES = ["menimani.jp"];

export function allowed(origin) {
  let url;
  try {
    url = new URL(origin);
  } catch {
    return false;
  }
  // A page under development, on any port
  if (url.hostname === "localhost" || url.hostname === "127.0.0.1") return true;
  return url.protocol === "https:" && SITES.some((site) => url.hostname === site || url.hostname.endsWith(`.${site}`));
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin");
    // The pages of fonts.menimani.jp itself ask without Origin.
    if (origin !== null && !allowed(origin)) {
      return new Response("This site may not use the fonts.\n", { status: 403, headers: { Vary: "Origin", "Cache-Control": "no-store" } });
    }
    const file = await env.ASSETS.fetch(request);
    const response = new Response(file.body, file);
    response.headers.set("Vary", "Origin");
    if (origin !== null) response.headers.set("Access-Control-Allow-Origin", origin);
    // The name of a file changes with its content.
    if (response.ok) response.headers.set("Cache-Control", "public, max-age=31536000, immutable");
    return response;
  },
};
