import { forward } from "../../../edge";
export async function GET(
  request: Request,
  ctx: { params: Promise<{ segments: string[] }> },
) {
  const { segments } = await ctx.params;
  if (!segments.every((s) => /^[a-zA-Z0-9_-]+$/.test(s)))
    return new Response(null, { status: 404 });
  return forward(request, "/api/v1/" + segments.join("/") + "/");
}
export const POST = GET;
