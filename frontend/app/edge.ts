import { isIP } from "node:net";

export async function forward(request: Request, path: string) {
  const origin = process.env.VERDICT_API;
  const headers = new Headers();
  for (const name of [
    "cookie",
    "origin",
    "referer",
    "x-csrftoken",
    "content-type",
  ]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (origin) {
    const ip = request.headers
      .get("x-forwarded-for")
      ?.split(",")
      .at(-1)
      ?.trim();
    if (!ip || !isIP(ip)) return new Response(null, { status: 400 });
    headers.set("X-Verdict-IP", ip);
    const token = await fetch(
      "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=" +
        encodeURIComponent(origin),
      {
        headers: { "Metadata-Flavor": "Google" },
        cache: "no-store",
        signal: AbortSignal.timeout(5000),
      },
    );
    if (!token.ok) return new Response(null, { status: 503 });
    headers.set("X-Serverless-Authorization", "Bearer " + (await token.text()));
  }
  let body;
  if (request.method === "POST") {
    if (Number(request.headers.get("content-length")) > 4096)
      return new Response(null, { status: 413 });
    body = await request.arrayBuffer();
    if (body.byteLength > 4096) return new Response(null, { status: 413 });
  }
  const result = await fetch((origin || "http://127.0.0.1:8000") + path, {
    headers,
    body,
    method: request.method,
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(85000),
  });
  const out = new Headers({
    "cache-control": "private, no-store",
    "content-type": result.headers.get("content-type") || "application/json",
  });
  for (const c of result.headers.getSetCookie()) out.append("Set-Cookie", c);
  return new Response(result.body, { headers: out, status: result.status });
}
