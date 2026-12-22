// Namma Ration Kadai: community "open / closed" reports.
// Cloudflare Worker + D1 (binding DB). Stores no IPs: only a salted daily hash for spam limits.
//   GET  /status?shops=ID1,ID2      -> { ID: { open, closed, latest, ts } } for the last WINDOW
//   POST /report {shop,status,device} -> { ok, status: {...} }
const WINDOW_MS = 2 * 60 * 60 * 1000;   // reports count for 2 hours
const SAME_SHOP_GAP_MS = 10 * 60 * 1000; // one report per person per shop per 10 min
const MAX_PER_HOUR = 20;                 // per person, all shops
const ORIGINS = ['https://i-am-sarath.github.io', 'http://localhost:8000', 'http://127.0.0.1:8000'];
const SHOP_RE = /^[0-9]{2}[A-Z0-9]{3,12}$/;

const cors = origin => ({
  'Access-Control-Allow-Origin': ORIGINS.includes(origin) ? origin : ORIGINS[0],
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
  'Vary': 'Origin',
});
const json = (data, status, origin, extra = {}) =>
  new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json', ...cors(origin), ...extra } });

async function sha(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].slice(0, 12).map(b => b.toString(16).padStart(2, '0')).join('');
}

async function statusFor(db, shops, now) {
  const out = {};
  if (!shops.length) return out;
  const q = `SELECT shop, status, MAX(ts) AS ts, COUNT(*) AS n FROM reports
             WHERE ts > ? AND shop IN (${shops.map(() => '?').join(',')}) GROUP BY shop, status`;
  const { results } = await db.prepare(q).bind(now - WINDOW_MS, ...shops).all();
  for (const r of results) {
    const s = out[r.shop] ||= { open: 0, closed: 0, latest: null, ts: 0 };
    s[r.status] = r.n;
    if (r.ts > s.ts) { s.ts = r.ts; s.latest = r.status; }
  }
  return out;
}

export default {
  async fetch(req, env) {
    const origin = req.headers.get('Origin') || '';
    const url = new URL(req.url);
    const now = Date.now();
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(origin) });

    if (req.method === 'GET' && url.pathname === '/status') {
      const shops = (url.searchParams.get('shops') || '').toUpperCase().split(',').filter(s => SHOP_RE.test(s)).slice(0, 30);
      return json(await statusFor(env.DB, shops, now), 200, origin, { 'Cache-Control': 'public, max-age=30' });
    }

    if (req.method === 'POST' && url.pathname === '/report') {
      if (origin && !ORIGINS.includes(origin)) return json({ error: 'origin' }, 403, origin);
      let body; try { body = await req.json(); } catch { return json({ error: 'bad json' }, 400, origin); }
      const shop = String(body.shop || '').toUpperCase(), status = body.status, device = String(body.device || '').slice(0, 40);
      if (!SHOP_RE.test(shop) || !['open', 'closed'].includes(status) || device.length < 8) return json({ error: 'invalid' }, 400, origin);
      const ip = req.headers.get('CF-Connecting-IP') || '';
      const day = new Date(now).toISOString().slice(0, 10);
      const who = await sha(`${ip}|${day}|namma-ration`);
      const recent = await env.DB.prepare(
        `SELECT
           SUM(CASE WHEN shop = ?1 AND ts > ?2 AND (who = ?3 OR device = ?4) THEN 1 ELSE 0 END) AS same,
           SUM(CASE WHEN ts > ?5 AND (who = ?3 OR device = ?4) THEN 1 ELSE 0 END) AS hour
         FROM reports WHERE ts > ?5`
      ).bind(shop, now - SAME_SHOP_GAP_MS, who, device, now - 3600e3).first();
      if ((recent?.same || 0) > 0) return json({ error: 'too soon' }, 429, origin);
      if ((recent?.hour || 0) >= MAX_PER_HOUR) return json({ error: 'too many' }, 429, origin);
      await env.DB.prepare('INSERT INTO reports (shop, status, device, who, ts) VALUES (?, ?, ?, ?, ?)').bind(shop, status, device, who, now).run();
      if (Math.random() < 0.02) await env.DB.prepare('DELETE FROM reports WHERE ts < ?').bind(now - 7 * 864e5).run();
      return json({ ok: true, status: (await statusFor(env.DB, [shop], now))[shop] }, 200, origin);
    }
    return json({ error: 'not found' }, 404, origin);
  },
};
