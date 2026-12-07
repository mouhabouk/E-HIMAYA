// The phone app's service worker (platform 1.15.0). The server puts `const EH = {version, shell, offline, keep_ms}`
// before this file (ehimaya/mobile.py). The client's files open without the network; the incidents and the requests
// the staff read in the field are kept read-only for keep_ms; nothing else is kept, and nothing is written offline.
const SHELL = 'eh-shell-' + EH.version;
const DATA = 'eh-data';
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const models = EH.offline.map(esc).join('|');
// what a field screen reads: the session, the apps, and the kept models (list, board, form, fields, timeline, names)
const KEEP = [
  /^\/api\/session$/, /^\/api\/apps$/, /^\/api\/apps\/[a-z_]+\/overview$/, /^\/api\/m\/[a-z_.]+\/names$/,
  ...(models ? [new RegExp(`^/api/m/(${models})(/[0-9]+)?(/fields|/timeline)?$`), new RegExp(`^/api/kanban/(${models})$`)] : []),
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(EH.shell)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('eh-shell-') && k !== SHELL).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('message', (e) => {
  if (e.data === 'clear') e.waitUntil(caches.delete(DATA));  // sign-out, sign-in, or a refused session
});

async function kept(req) {
  const hit = await (await caches.open(DATA)).match(req);
  if (!hit) return null;
  const at = Number(hit.headers.get('x-eh-kept') || 0);
  if (Date.now() - at > EH.keep_ms) return null;
  const h = new Headers(hit.headers); h.set('x-eh-offline', new Date(at).toISOString());
  return new Response(await hit.blob(), { status: hit.status, headers: h });
}

async function fresh(req) {
  try {
    const r = await fetch(req);
    if (r.ok) {
      const h = new Headers(r.headers); h.set('x-eh-kept', String(Date.now()));
      await (await caches.open(DATA)).put(req, new Response(await r.clone().blob(), { status: r.status, headers: h }));
    } else if (r.status === 401) {
      await caches.delete(DATA);
    }
    return r;
  } catch (err) {
    const k = await kept(req);
    if (k) return k;
    throw err;
  }
}

self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (u.origin !== location.origin || e.request.method !== 'GET') return;  // writes always go to the server
  if (u.pathname.startsWith('/api/')) {
    if (KEEP.some((re) => re.test(u.pathname))) e.respondWith(fresh(e.request));
    return;
  }
  if (u.pathname === '/' || EH.shell.includes(u.pathname)) {
    // the client's own files: the network first (an update shows at once), the kept copy without it
    e.respondWith(fetch(e.request).catch(() => caches.match(u.pathname === '/' ? '/' : e.request, { ignoreSearch: true })));
  }
});
