// Shows public/ on this computer: node scripts/serve.mjs [port]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const PUBLIC = fileURLToPath(new URL("../public", import.meta.url));
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2" };
const port = Number(process.argv[2] ?? 8788);

createServer(async (request, response) => {
  const path = normalize(decodeURIComponent(new URL(request.url, `http://localhost:${port}`).pathname));
  const name = join(PUBLIC, path.endsWith("\\") || path.endsWith("/") ? join(path, "index.html") : path);
  try {
    const file = await readFile(name);
    response.writeHead(200, { "Content-Type": TYPES[extname(name)] ?? "application/octet-stream", "Access-Control-Allow-Origin": "*" });
    response.end(file);
  } catch {
    response.writeHead(404, { "Content-Type": "text/plain" });
    response.end("Not found\n");
  }
}).listen(port, "127.0.0.1", () => console.log(`http://localhost:${port}/`));
