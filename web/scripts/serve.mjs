// Shows public/ on this computer the way Cloudflare does: node scripts/serve.mjs [port]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import worker from "../worker.mjs";

const PUBLIC = fileURLToPath(new URL("../public", import.meta.url));
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2" };
const port = Number(process.argv[2] ?? 8788);

const ASSETS = {
  async fetch(request) {
    const path = normalize(decodeURIComponent(new URL(request.url).pathname));
    const name = join(PUBLIC, path.endsWith("\\") || path.endsWith("/") ? join(path, "index.html") : path);
    try {
      return new Response(await readFile(name), { headers: { "Content-Type": TYPES[extname(name)] ?? "application/octet-stream" } });
    } catch {
      return new Response("Not found\n", { status: 404 });
    }
  },
};

createServer(async (incoming, outgoing) => {
  const request = new Request(new URL(incoming.url, `http://localhost:${port}`), { headers: incoming.headers });
  const response = request.url.includes("/files/") ? await worker.fetch(request, { ASSETS }) : await ASSETS.fetch(request);
  outgoing.writeHead(response.status, Object.fromEntries(response.headers));
  outgoing.end(Buffer.from(await response.arrayBuffer()));
}).listen(port, "127.0.0.1", () => console.log(`http://localhost:${port}/`));
