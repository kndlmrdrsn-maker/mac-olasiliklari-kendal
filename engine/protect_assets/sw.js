// Şifreli site hizmet çalışanı: her isteği şifreli dosyadan (c/<HMAC>) çözerek sunar.
// Anahtarlar yalnızca bu tarayıcının IndexedDB'sinde, dışa aktarılamaz CryptoKey olarak durur.
const SCOPE = new URL(self.registration.scope).pathname;
const TYPES = { html: "text/html; charset=utf-8", js: "text/javascript; charset=utf-8", css: "text/css; charset=utf-8",
  json: "application/json; charset=utf-8", svg: "image/svg+xml", png: "image/png", ico: "image/x-icon",
  txt: "text/plain; charset=utf-8", csv: "text/csv; charset=utf-8", md: "text/plain; charset=utf-8" };

function db() {
  return new Promise((ok, no) => {
    const r = indexedDB.open("foam-kilit", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("k");
    r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error);
  });
}
async function getKeys() {
  const d = await db();
  return new Promise(ok => { const q = d.transaction("k").objectStore("k").get("keys"); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); });
}
async function clearKeys() {
  const d = await db();
  return new Promise(ok => { const t = d.transaction("k", "readwrite"); t.objectStore("k").delete("keys"); t.oncomplete = ok; t.onerror = ok; });
}
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");

async function serve(req, rel, k) {
  if (rel === "" || rel.endsWith("/")) rel += "index.html";
  const name = hex(await crypto.subtle.sign("HMAC", k.mac, new TextEncoder().encode(rel))).slice(0, 40);
  let res = await fetch(SCOPE + "c/" + name, { cache: "no-cache" });
  if (res.status === 404 && !/\.[a-z0-9]+$/i.test(rel)) {  // klasör adı sonda "/" olmadan yazılmış
    return Response.redirect(SCOPE + rel + "/", 302);
  }
  if (!res.ok) return new Response("Bulunamadı", { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
  const buf = await res.arrayBuffer();
  let plain;
  try {
    plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: buf.slice(0, 12), additionalData: new TextEncoder().encode(rel) }, k.enc, buf.slice(12));
  } catch (e) {  // şifre değişti: anahtarı sil, giriş sayfasına dön
    await clearKeys();
    return fetch(SCOPE + "index.html", { cache: "no-cache" });
  }
  const ext = (rel.match(/\.([a-z0-9]+)$/i) || [, "html"])[1].toLowerCase();
  return new Response(plain, { headers: { "content-type": TYPES[ext] || "application/octet-stream", "cache-control": "no-store" } });
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !u.pathname.startsWith(SCOPE)) return;
  const rel = decodeURIComponent(u.pathname.slice(SCOPE.length));
  if (rel === "sw.js" || rel.startsWith("c/")) return;
  e.respondWith((async () => {
    const k = await getKeys();
    if (!k) return fetch(e.request);  // giriş yapılmamış: sunucudaki giriş sayfası
    return serve(e.request, rel, k);
  })());
});
