export const dynamic = 'force-dynamic';
export const maxDuration = 60;

export async function POST(req: Request) {
  const backend = process.env.BACKEND_URL || 'http://127.0.0.1:8000';
  const body = await req.text();

  const upstream = await fetch(`${backend}/api/runs/batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    cache: 'no-store',
  });

  if (!upstream.ok || !upstream.body) {
    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: { 'Content-Type': 'application/json' },
    });
  }

  return new Response(upstream.body, {
    status: 200,
    headers: {
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache, no-transform',
      Connection: 'keep-alive',
      'X-Accel-Buffering': 'no',
    },
  });
}
