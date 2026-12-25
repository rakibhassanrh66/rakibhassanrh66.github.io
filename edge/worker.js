// Paths that belong to the Django server. Everything else is a static file.
const SERVER = /^\/(api|panel|enter|account|static|media|get)(\/|$)/;

const asleep = (wantsPage) => wantsPage
  ? new Response(`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="15"><title>Waking up</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b1418;color:#e9eef0;font:1.1rem/1.6 system-ui}main{max-width:26rem;padding:2rem}a{color:#00e5f0}</style><main><h1>The server is asleep</h1><p>It is starting now. This page tries again every 15 seconds. After a long run the server has to rest, which can take up to two hours.</p><p><a href="/">Back to the website</a></p></main></html>`, { status: 503, headers: { 'content-type': 'text/html; charset=utf-8', 'retry-after': '15', 'cache-control': 'no-store' } })
  : Response.json({ error: 'The server is asleep. Try again in a minute.' }, { status: 503, headers: { 'retry-after': '60' } });

// The CV and resume are made from the panel. When the server sleeps, the last copy is served, then the one shipped with the site.
async function document(request, env, ctx, path) {
  const key = new Request(`https://rakib.srown.com${path}`);
  try {
    const res = await fetch(env.ORIGIN + path, { headers: { 'x-edge-key': env.EDGE_KEY, 'x-edge-host': 'rakib.srown.com', 'x-edge-ip': request.headers.get('cf-connecting-ip') ?? '' }, signal: AbortSignal.timeout(8000) });
    if (!res.ok || res.headers.get('x-portfolio') !== '1') throw new Error('asleep');
    const file = await res.arrayBuffer();
    const headers = { 'content-type': 'application/pdf', 'content-disposition': res.headers.get('content-disposition') ?? 'inline' };
    ctx.waitUntil(caches.default.put(key, new Response(file, { headers: { ...headers, 'cache-control': 'public, max-age=2592000' } })));
    return new Response(file, { headers: { ...headers, 'cache-control': 'public, max-age=60' } });
  } catch {
    return (await caches.default.match(key)) ?? env.ASSETS.fetch(request);
  }
}

async function content(request, env, headers, ctx) {
  const key = new Request('https://rakib.srown.com/api/content');
  const cors = (res) => { const h = new Headers(res.headers); h.set('access-control-allow-origin', '*'); h.set('cache-control', 'public, max-age=60'); return new Response(res.body, { status: res.status, headers: h }); };
  try {
    const res = await fetch(env.ORIGIN + '/api/content', { headers, signal: AbortSignal.timeout(6000) });
    if (!res.ok || res.headers.get('x-portfolio') !== '1') throw new Error('asleep');
    const text = await res.text();
    ctx.waitUntil(caches.default.put(key, new Response(text, { headers: { 'content-type': 'application/json', 'cache-control': 'public, max-age=604800' } })));
    return cors(new Response(text, { headers: { 'content-type': 'application/json' } }));
  } catch {
    const kept = await caches.default.match(key);
    return kept ? cors(kept) : asleep(false);
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const paper = { '/Rakib_Hassan_CV.pdf': '/api/cv.pdf', '/Rakib_Hassan_Resume.pdf': '/api/resume.pdf' }[url.pathname];
    if (paper) return document(request, env, ctx, paper);
    if (!SERVER.test(url.pathname)) return env.ASSETS.fetch(request);
    if (request.headers.get('cf-visitor')?.includes('"http"')) return Response.redirect(url.href.replace('http:', 'https:'), 301);

    const headers = new Headers(request.headers);
    for (const name of ['x-edge-key', 'x-edge-ip', 'x-edge-host']) headers.delete(name); // never trust these from visitors
    headers.set('x-edge-key', env.EDGE_KEY);
    headers.set('x-edge-ip', request.headers.get('cf-connecting-ip') ?? '');
    headers.set('x-edge-host', url.host);
    // Site texts stay available while the server sleeps: the last good copy is kept at the edge.
    if (request.method === 'GET' && url.pathname === '/api/content') return content(request, env, headers, ctx);
    const wantsPage = (request.headers.get('accept') ?? '').includes('text/html');
    try {
      const res = await fetch(env.ORIGIN + url.pathname + url.search, { method: request.method, headers, body: request.body, redirect: 'manual', signal: AbortSignal.timeout(60_000) });
      const own = res.headers.get('x-portfolio') === '1'; // set by Django; missing when the host itself answers for a sleeping server
      return own || res.status < 500 ? res : asleep(wantsPage);
    } catch {
      return asleep(wantsPage);
    }
  },
};
