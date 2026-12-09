{
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = x => x == null || isNaN(x) ? "—" : (x < 0.005 ? "<%1" : (x < 0.095 ? "%" + (Math.round(x * 1000) / 10).toString().replace(".", ",") : "%" + Math.round(x * 100)));
const num = (x, d = 2) => x == null ? "—" : Number(x).toFixed(d).replace(".", ",");
const MON = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
const WD = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];
const fdate = iso => { const [y, m, d] = iso.slice(0, 10).split("-").map(Number); const dt = new Date(y, m - 1, d); return `${WD[dt.getDay()]} ${d} ${MON[m - 1]} ${y}`; };
const fdt = iso => { if (!iso) return "—"; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString("tr-TR", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); };
const daysAgo = iso => Math.floor((Date.now() - new Date(iso).getTime()) / 864e5);
const S = { idx: null, L: {}, EV: {}, lg: null, sel: null, tab: "maclar", liveSel: null, repSel: null };
const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };

async function getJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(path + " → HTTP " + r.status);
  return r.json();
}
function outage(msg) {
  $("#global-alert").innerHTML = `<div class="alert" role="alert"><b>Geçici kesinti.</b> ${esc(msg)} <button id="retry" class="badge">Yeniden dene</button></div>`;
  $("#retry").onclick = () => { $("#global-alert").innerHTML = ""; boot(); };
}

async function boot() {
  try { S.idx = await getJSON("data/index.json"); }
  catch (e) { outage("Veri dizini yüklenemedi (" + e.message + ")."); $("#fresh").textContent = "Veri yüklenemedi"; return; }
  const ok = S.idx.leagues.filter(l => l.status !== "outage");
  $("#leagues").innerHTML = S.idx.leagues.map(l => `<button data-lg="${esc(l.id)}" aria-selected="false">${esc(l.short || l.name)}${l.status === "stale" ? " (veri eski)" : (l.status !== "ok" ? " (kapalı)" : "")}</button>`).join("");
  $("#leagues").onclick = e => { const b = e.target.closest("button"); if (b) { location.hash = "lig-" + b.dataset.lg; } };
  const saved = store.get("foam.lg");
  S.lg = (ok.find(l => l.id === saved) || ok[0] || S.idx.leagues[0] || {}).id;
  route();
}

async function loadLeague(id) {
  if (!S.L[id]) {
    try { S.L[id] = await getJSON(`data/league_${id}.json`); }
    catch (e) { outage("Lig verisi yüklenemedi (" + e.message + ")."); return false; }
  }
  return true;
}
async function loadEval(id) {
  if (!S.EV[id]) { try { S.EV[id] = await getJSON(`data/eval_${id}.json`); } catch (e) { S.EV[id] = null; } }
  return S.EV[id];
}

async function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h.startsWith("lig-")) { S.lg = h.slice(4); S.sel = null; S.tab = "maclar"; store.set("foam.lg", S.lg); }
  else if (h.startsWith("m-")) { S.tab = "maclar"; S.sel = h.slice(2); }
  else if (["maclar", "canli", "dogrulama", "puan", "kaynaklar"].includes(h)) S.tab = h;
  const info = S.idx.leagues.find(l => l.id === S.lg);
  document.querySelectorAll("#leagues button").forEach(b => b.setAttribute("aria-selected", b.dataset.lg === S.lg));
  document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === S.tab));
  ["maclar", "canli", "dogrulama", "puan", "kaynaklar"].forEach(t => $("#v-" + t).classList.toggle("hide", t !== S.tab));
  if (!info) return;
  if (info.status === "outage") { $("#fresh").textContent = "Veri alınamadı"; outage(info.reason || ""); return; }
  if (!(await loadLeague(S.lg))) return;
  const L = S.L[S.lg];
  const ev = await loadEval(S.lg);
  freshness(L, info);
  if (S.tab === "maclar") renderFixtures(L, ev);
  if (S.tab === "canli") renderLive(L);
  if (S.tab === "dogrulama") renderEval(L, ev);
  if (S.tab === "puan") renderTable(L);
  if (S.tab === "kaynaklar") renderSources(L);
}

function freshness(L, info) {
  const f = L.freshness, sd = f.stale_days, built = daysAgo(L.generated_at);
  const src = (f.sources || []).filter(s => s.source && s.source.startsWith("Wikipedia")).slice(-1)[0];
  let warn = sd != null && sd > 10 || built > 3;
  let t = `<b>${esc(L.name)}</b> · Son sonuç: ${f.last_result_date ? fdate(f.last_result_date) : "—"}${sd != null ? ` (${sd} gün önce)` : ""} · Hesaplama: ${fdt(L.generated_at)}`;
  if (src) t += ` · Güncel sezon kaynağı: Wikipedia (sayfa güncelleme: ${esc(src.page_update_field || "?")})`;
  if (built > 3) t += `<br><b>Uyarı:</b> sayfa ${built} gündür yeniden hesaplanmadı; son maçlar olasılıklara yansımamış olabilir.`;
  else if (sd != null && sd > 10) t += `<br><b>Uyarı:</b> kaynakta ${sd} gündür yeni sonuç yok.`;
  if (L.gate.fresh_ok === false) { t += `<br><b>Veri eski:</b> son sonuç ${sd} gün önce. Olasılıklar son maçları içermez ve kayda alınmaz.`; warn = true; }
  if (!L.gate.ok) { t += `<br><b>Bu lig yayın kapısını geçemedi</b> (${esc(L.gate.rule)}); olasılıklar yalnızca bilgi amaçlıdır.`; warn = true; }
  if ((f.errors || []).length) t += `<br>Veri uyarısı: ${esc(f.errors.join("; "))}`;
  $("#fresh").innerHTML = t;
  $("#fresh").classList.toggle("warn", warn);
}

const MKEY = { "1x2": "1x2_logloss", ou: "ou25_logloss", btts: "btts_logloss", score: "score_logloss", ht: "ht1x2_logloss", htft: "htft_logloss" };
function badge(ev, k) {
  if (!ev) return "";
  const t = ev.periods.test, m = t.model[MKEY[k]], c = t.climatology[MKEY[k]];
  if (m == null || c == null) return `<span class="badge">sınanmadı</span>`;
  return m < c ? `<span class="badge ok" title="Son sınav log loss: model ${m}, lig frekansı ${c}">sınavda ortalamadan iyi</span>`
    : `<span class="badge bad" title="Son sınav log loss: model ${m}, lig frekansı ${c}">sınavda lig ortalamasını geçemedi</span>`;
}

function fxTime(f) { return f.time_known ? `${fdate(f.date)} ${esc(f.time)}` : `${fdate(f.date)} haftası · saat açıklanmadı`; }

function renderFixtures(L, ev) {
  const fx = L.fixtures;
  if (!fx.length) { $("#fixtures").innerHTML = `<div class="empty">Önümüzdeki ${21} gün için fikstür bulunamadı.</div>`; $("#detail").innerHTML = ""; return; }
  let html = "", last = "";
  for (const f of fx) {
    const g = f.status === "upcoming" ? fdate(f.date) : "Sonucu kaynakta olmayan geçmiş maçlar";
    if (g !== last) { html += `<div class="day">${esc(g)}${f.status === "upcoming" && !f.time_known ? " · planlanan hafta" : ""}</div>`; last = g; }
    const x = f.markets["1x2"];
    html += `<button class="fx" data-id="${esc(f.id)}" aria-current="${f.id === S.sel}">
      <div class="t"><span>${esc(f.home)}</span><span>${esc(f.away)}</span></div>
      <div class="bar" aria-hidden="true"><i class="H" style="width:${x.H * 100}%"></i><i class="D" style="width:${x.D * 100}%"></i><i class="A" style="width:${x.A * 100}%"></i></div>
      <div class="p"><span>1 ${pct(x.H)}</span><span>X ${pct(x.D)}</span><span>2 ${pct(x.A)}</span></div></button>`;
  }
  $("#fixtures").innerHTML = html;
  $("#fixtures").onclick = e => { const b = e.target.closest(".fx"); if (b) { S.jump = innerWidth <= 900; location.hash = "m-" + b.dataset.id; } };
  const f = fx.find(f => f.id === S.sel) || fx[0];
  S.sel = f.id;
  document.querySelectorAll(".fx").forEach(b => b.setAttribute("aria-current", b.dataset.id === f.id));
  renderDetail(L, f, ev);
  if (S.jump) { S.jump = false; $("#detail").scrollIntoView({ block: "start" }); }
}

function heat(p, max) { const a = Math.min(1, p / max); return `rgba(244,247,242,${0.12 + 0.88 * a})`; }

function renderDetail(L, f, ev) {
  const m = f.markets, x = m["1x2"];
  const grid = m.score_grid; const gmax = Math.max(...grid.flat());
  const sg = `<div class="pitch"><div class="cap"><span>Ev gol ↓ / Dep gol →</span><span>Diğer skorlar ${pct(m.score_other)}</span></div>
    <table><thead><tr><th></th>${grid[0].map((_, j) => `<th>${j}</th>`).join("")}</tr></thead><tbody>
    ${grid.map((r, i) => `<tr><th>${i}</th>${r.map(v => `<td style="background:${heat(v, gmax)}">${v >= 0.005 ? Math.round(v * 100) : ""}</td>`).join("")}</tr>`).join("")}
    </tbody></table></div>`;
  const ou = Object.entries(m.ou).map(([l, v]) => `<tr><td>${l.replace(".", ",")} gol</td><td>${pct(v.over)}</td><td>${pct(v.under)}</td></tr>`).join("");
  const tg = side => Object.entries(m.team_goals[side]).map(([l, v]) => `<td>${pct(v)}</td>`).join("");
  const ah = m.handicap.ah, eu = m.handicap;
  const hf = m.htft, lab = { "1": f.home, "X": "Beraberlik", "2": f.away };
  const htftTbl = `<table class="m"><thead><tr><th>İlk yarı ＼ Maç sonu</th><th>1</th><th>X</th><th>2</th></tr></thead><tbody>
    ${["1", "X", "2"].map(a => `<tr><td>${a} (${esc(lab[a])})</td>${["1", "X", "2"].map(b => `<td>${pct(hf[a + "/" + b])}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  $("#detail").innerHTML = `<article class="card">
   ${f.status !== "upcoming" ? `<div class="alert">Bu maçın tarihi geçti ancak sonucu kaynakta yok (ertelenmiş olabilir). Olasılıklar bilgi amaçlıdır ve kayda alınmaz.</div>` : ""}
   <div class="match-h"><div class="tm">${esc(f.home)}</div><div class="vs">ev · dep</div><div class="tm r">${esc(f.away)}</div></div>
   <div class="meta">${fxTime(f)}${f.round ? " · " + esc(f.round) : ""} · Tahmin: ${fdt(f.predicted_at)} · Beklenen gol ${num(m.xg.H, 1)} – ${num(m.xg.A, 1)}</div>
   <div class="big" role="img" aria-label="Ev ${pct(x.H)}, beraberlik ${pct(x.D)}, deplasman ${pct(x.A)}">
     <div style="background:var(--h)"><div class="n">${pct(x.H)}</div><div class="l">${esc(f.home)} kazanır</div></div>
     <div style="background:var(--d)"><div class="n">${pct(x.D)}</div><div class="l">Beraberlik</div></div>
     <div style="background:var(--a)"><div class="n">${pct(x.A)}</div><div class="l">${esc(f.away)} kazanır</div></div>
   </div>
   <div class="note">Maç sonucu ${badge(ev, "1x2")} · <a href="#canli" id="golive">Bu maç için canlı hesaplayıcı</a></div>
   <ul class="explain">${f.explain.map(s => `<li>${esc(s)}</li>`).join("")}</ul>
   <div class="two">
     <div><h3>Muhtemel skorlar (%) ${badge(ev, "score")}</h3>${sg}
       <p class="note">En olası: ${m.scores.slice(0, 4).map(s => `${s.h}-${s.a} ${pct(s.p)}`).join(" · ")}</p></div>
     <div><h3>Goller</h3>
       <table class="m"><thead><tr><th>Toplam</th><th>Üst</th><th>Alt</th></tr></thead><tbody>${ou}</tbody></table>
       <p class="note">2,5 alt/üst ${badge(ev, "ou")}</p>
       <table class="m"><thead><tr><th>Karşılıklı gol</th><th>Var</th><th>Yok</th></tr></thead><tbody><tr><td>KG ${badge(ev, "btts")}</td><td>${pct(m.btts.yes)}</td><td>${pct(m.btts.no)}</td></tr></tbody></table>
       <table class="m"><thead><tr><th>Takım golü (üst)</th><th>0,5</th><th>1,5</th><th>2,5</th></tr></thead><tbody>
         <tr><td>${esc(f.home)}</td>${tg("H")}</tr><tr><td>${esc(f.away)}</td>${tg("A")}</tr></tbody></table>
     </div>
   </div>
   <div class="two">
     <div><h3>Çifte şans ve handikap</h3>
       <table class="m"><tbody>
         <tr><td>1X (${esc(f.home)} kaybetmez)</td><td>${pct(m.dc["1X"])}</td></tr>
         <tr><td>12 (beraberlik olmaz)</td><td>${pct(m.dc["12"])}</td></tr>
         <tr><td>X2 (${esc(f.away)} kaybetmez)</td><td>${pct(m.dc["X2"])}</td></tr>
         <tr><td>${esc(f.home)} −1,5 (2+ farkla kazanır)</td><td>${pct(ah["-1.5"])}</td></tr>
         <tr><td>${esc(f.home)} +1,5 (en fazla 1 farkla kaybeder)</td><td>${pct(ah["1.5"])}</td></tr>
         <tr><td>${esc(f.away)} −1,5</td><td>${pct(1 - ah["1.5"])}</td></tr>
         <tr><td>Avrupa handikap ev −1: 1 / X / 2</td><td>${pct(eu["eu_home_-1"].H)} / ${pct(eu["eu_home_-1"].D)} / ${pct(eu["eu_home_-1"].A)}</td></tr>
         <tr><td>Avrupa handikap ev +1: 1 / X / 2</td><td>${pct(eu["eu_home_+1"].H)} / ${pct(eu["eu_home_+1"].D)} / ${pct(eu["eu_home_+1"].A)}</td></tr>
       </tbody></table><p class="note">Çifte şans ve handikap aynı skor tablosundan türetilir; ayrıca sınanmadı.</p></div>
     <div><h3>Yarılar</h3>
       <table class="m"><thead><tr><th></th><th>1</th><th>X</th><th>2</th></tr></thead><tbody>
         <tr><td>İlk yarı ${badge(ev, "ht")}</td><td>${pct(m.ht_1x2.H)}</td><td>${pct(m.ht_1x2.D)}</td><td>${pct(m.ht_1x2.A)}</td></tr>
         <tr><td>Yalnız 2. yarı</td><td>${pct(m.h2_1x2.H)}</td><td>${pct(m.h2_1x2.D)}</td><td>${pct(m.h2_1x2.A)}</td></tr></tbody></table>
       <table class="m"><thead><tr><th>Üst olasılığı</th><th>0,5</th><th>1,5</th><th>2,5</th></tr></thead><tbody>
         <tr><td>İlk yarı</td>${["0.5", "1.5", "2.5"].map(l => `<td>${pct(m.ht_ou[l])}</td>`).join("")}</tr>
         <tr><td>2. yarı</td>${["0.5", "1.5", "2.5"].map(l => `<td>${pct(m.h2_ou[l])}</td>`).join("")}</tr></tbody></table>
       <p class="note">Daha çok gol olacak yarı: ilk ${pct(m.more_goals_half.first)} · eşit ${pct(m.more_goals_half.equal)} · ikinci ${pct(m.more_goals_half.second)}</p>
     </div>
   </div>
   <h3>İlk yarı / maç sonu ${badge(ev, "htft")}</h3><div class="scroll">${htftTbl}</div>
   <p class="note">Model sürümü: ${esc(f.model_version)}. Tüm pazarlar aynı ortak skor dağılımından türetilir; birbirleriyle matematiksel olarak tutarlıdır.</p>
  </article>`;
  $("#golive").onclick = e => { S.liveSel = f.id; };
}

/* ---------------- canlı & yeniden oynatma ---------------- */
function liveParams(L, lh, la) { return { lh, la, half: L.half }; }
function stepper(id, label, v) { return `<label>${label}<span class="step"><button type="button" data-s="${id}" data-d="-1" aria-label="${label} azalt">−</button><output id="${id}">${v}</output><button type="button" data-s="${id}" data-d="1" aria-label="${label} artır">+</button></span></label>`; }

function renderLive(L) {
  const up = L.fixtures;
  const rep = L.replay || [];
  if (!S.liveSel || !up.find(f => f.id === S.liveSel)) S.liveSel = up[0]?.id;
  if (!S.repSel || !rep.find(r => r.id === S.repSel)) S.repSel = rep[rep.length - 1]?.id;
  $("#v-canli").innerHTML = `
  <div class="alert"><b>Gerçek zamanlı veri akışı bağlı değil.</b> İzinli ve ücretsiz bir canlı kaynak bulunmadığı için canlı hesap iki modda çalışır: <b>manuel giriş</b> (dakika ve skoru siz girersiniz) ve <b>tarihsel yeniden oynatma</b> (gol dakikaları kayıtlı geçmiş maçlar). Kırmızı kart, şut ve xG modele girmez: bunları sınayacak izinli tarihçeli veri yok.</div>
  <div class="two" style="margin-top:0">
   <section class="card"><h2>Manuel canlı hesap</h2>
    ${up.length ? `<label class="note">Maç <select id="lv-m">${up.map(f => `<option value="${esc(f.id)}" ${f.id === S.liveSel ? "selected" : ""}>${esc(f.home)} – ${esc(f.away)} (${fdate(f.date)})</option>`).join("")}</select></label>
    <div class="live">
      <label>Dakika: <b id="lv-tv">0</b><input type="range" id="lv-t" min="0" max="90" step="1" value="0"></label>
      ${stepper("lv-h", "Ev skoru", 0)}${stepper("lv-a", "Dep. skoru", 0)}
    </div>
    <div class="live" id="lv-ht-row">${stepper("lv-hh", "Devre: ev", 0)}${stepper("lv-ha", "Devre: dep", 0)}<span class="note">İkinci yarıda devre skoru modele girer.</span></div>
    <div id="lv-out"></div>` : `<div class="empty">Hesaplanacak yaklaşan maç yok.</div>`}
   </section>
   <section class="card"><h2>Tarihsel yeniden oynatma</h2>
    ${rep.length ? `<label class="note">Geçmiş maç <select id="rp-m">${rep.map(r => `<option value="${esc(r.id)}" ${r.id === S.repSel ? "selected" : ""}>${esc(r.home)} ${r.hg}-${r.ag} ${esc(r.away)} (${fdate(r.date)})</option>`).join("")}</select></label>
     <label class="note" style="display:block;margin-top:10px">Dakika: <b id="rp-tv">0</b><input type="range" id="rp-t" min="0" max="90" value="0" style="width:100%"></label>
     <div class="legend"><span><i style="background:var(--h)"></i>Ev kazanır</span><span><i style="background:var(--d)"></i>Beraberlik</span><span><i style="background:var(--a)"></i>Dep. kazanır</span><span>Dikey çizgi = gol</span></div>
     <div class="fig" id="rp-fig"><svg id="rp-svg" role="img" aria-label="Dakikaya göre maç sonucu olasılıkları"></svg></div>
     <div id="rp-out"></div>
     <p class="note">Maç önü gol beklentileri, o maçın haftasından önceki verilerle eğitilmiş modelden gelir (kronolojik sınav kaydı). Bu mod gerçek canlı akış değildir; veri gecikmesi ölçülmez.</p>`
     : `<div class="empty">Bu ligde gol dakikası kayıtlı maç yok; yeniden oynatma yapılamıyor.</div>`}
   </section></div>`;
  if (up.length) wireManual(L);
  if (rep.length) wireReplay(L);
}

function liveBlock(r, home, away, minute, cur) {
  const sc = r.scores.slice(0, 5).map(s => `${s[0]}-${s[1]} ${pct(s[2])}`).join(" · ");
  const tot = cur[0] + cur[1];
  const lines = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5].filter(l => l > tot).slice(0, 3);
  return `<div class="big"><div style="background:var(--h)"><div class="n">${pct(r.x.H)}</div><div class="l">${esc(home)}</div></div>
    <div style="background:var(--d)"><div class="n">${pct(r.x.D)}</div><div class="l">Beraberlik</div></div>
    <div style="background:var(--a)"><div class="n">${pct(r.x.A)}</div><div class="l">${esc(away)}</div></div></div>
    <table class="m"><tbody>
     <tr><td>Sıradaki golü ${esc(home)} atar</td><td>${pct(r.next.H)}</td></tr>
     <tr><td>Sıradaki golü ${esc(away)} atar</td><td>${pct(r.next.A)}</td></tr>
     <tr><td>Başka gol olmaz</td><td>${pct(r.next.none)}</td></tr>
     ${lines.map(l => `<tr><td>Maç toplamı ${String(l).replace(".", ",")} üst</td><td>${pct(r.ou[l])}</td></tr>`).join("")}
     <tr><td>Karşılıklı gol</td><td>${pct(r.btts)}</td></tr></tbody></table>
    <p class="note">Olası maç sonu skorları: ${sc}</p>
    <p>${esc(`${Math.round(minute)}. dakika, skor ${cur[0]}-${cur[1]}. Kalan süreye göre ${home} ${pct(r.x.H)}, beraberlik ${pct(r.x.D)}, ${away} ${pct(r.x.A)}. Başka gol olmama olasılığı ${pct(r.next.none)}.`)}</p>`;
}

function wireManual(L) {
  const get = id => +$("#" + id).value || +$("#" + id).textContent;
  const upd = () => {
    const f = L.fixtures.find(f => f.id === $("#lv-m").value); S.liveSel = f.id;
    const t = +$("#lv-t").value; $("#lv-tv").textContent = t;
    const cur = [get("lv-h"), get("lv-a")];
    const inH2 = t >= 45;
    $("#lv-ht-row").classList.toggle("hide", !inH2);
    let ht = null;
    if (inH2) {
      let hh = Math.min(get("lv-hh"), cur[0]), ha = Math.min(get("lv-ha"), cur[1]);
      $("#lv-hh").textContent = hh; $("#lv-ha").textContent = ha; ht = [hh, ha];
    }
    const r = FOAM.live(liveParams(L, f.lh, f.la), t, cur, ht);
    $("#lv-out").innerHTML = liveBlock(r, f.home, f.away, t, cur);
  };
  $("#v-canli").querySelectorAll("[data-s]").forEach(b => b.onclick = () => {
    const o = $("#" + b.dataset.s); o.textContent = Math.max(0, Math.min(15, +o.textContent + +b.dataset.d));
    if (b.dataset.s === "lv-h" || b.dataset.s === "lv-a") { if ($("#lv-t").value < 45) { $("#lv-hh").textContent = $("#lv-h").textContent; $("#lv-ha").textContent = $("#lv-a").textContent; } }
    upd();
  });
  $("#lv-t").oninput = upd; $("#lv-m").onchange = upd;
  upd();
}

function scoreAt(r, t) {
  const gm = g => g.min > 90 ? 90 : g.min;
  const c = [0, 0]; for (const g of r.goals) if (gm(g) <= t) c[g.team === "H" ? 0 : 1]++;
  return c;
}
function replaySeries(L, r) {
  const out = [];
  for (let t = 0; t <= 90; t++) {
    const cur = scoreAt(r, t);
    const ht = t >= 45 ? [r.hthg, r.htag] : null;
    out.push(FOAM.live(liveParams(L, r.lh, r.la), t === 90 ? 89.999 : t, cur, ht));
  }
  return out;
}
let rpObs = null;
function wireReplay(L) {
  let r = L.replay.find(x => x.id === S.repSel), ser = replaySeries(L, r);
  const svg = $("#rp-svg");
  const draw = () => {
    const W = svg.clientWidth, H = svg.clientHeight; if (!W || !H) return;
    const t = +$("#rp-t").value, p = { l: 34, r: 10, t: 12, b: 26 };
    const X = m => p.l + (W - p.l - p.r) * m / 90, Y = v => p.t + (H - p.t - p.b) * (1 - v);
    const path = k => ser.map((s, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(s.x[k]).toFixed(1)}`).join("");
    const ticks = W < 520 ? [0, 45, 90] : [0, 15, 30, 45, 60, 75, 90];
    let s = [0, .25, .5, .75, 1].map(v => `<line x1="${p.l}" x2="${W - p.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${p.l - 6}" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="var(--mute)">${v * 100}</text>`).join("");
    s += ticks.map(m => `<text x="${X(m)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--mute)">${m}'</text>`).join("");
    s += r.goals.map(g => { const m = Math.min(90, g.min); return `<line x1="${X(m)}" x2="${X(m)}" y1="${p.t}" y2="${H - p.b}" stroke="${g.team === "H" ? "var(--h)" : "var(--a)"}" stroke-dasharray="3 3"/>`; }).join("");
    s += [["H", "var(--h)"], ["D", "var(--d)"], ["A", "var(--a)"]].map(([k, c]) => `<path d="${path(k)}" fill="none" stroke="${c}" stroke-width="2.5"/>`).join("");
    s += `<line x1="${X(t)}" x2="${X(t)}" y1="${p.t}" y2="${H - p.b}" stroke="var(--ink)" stroke-width="1.5"/>`;
    svg.innerHTML = s;
  };
  const upd = () => {
    const t = +$("#rp-t").value; $("#rp-tv").textContent = t;
    const cur = scoreAt(r, t);
    $("#rp-out").innerHTML = liveBlock(ser[t], r.home, r.away, t, cur) + `<p class="note">Gerçekleşen sonuç: ${esc(r.home)} ${r.hg}-${r.ag} ${esc(r.away)} (devre ${r.hthg}-${r.htag}).</p>`;
    draw();
  };
  $("#rp-m").onchange = () => { S.repSel = $("#rp-m").value; r = L.replay.find(x => x.id === S.repSel); ser = replaySeries(L, r); upd(); };
  $("#rp-t").oninput = upd;
  if (rpObs) rpObs.disconnect();
  rpObs = new ResizeObserver(draw); rpObs.observe(svg);
  upd();
}

/* ---------------- doğrulama ---------------- */
const NAMES = { model: "Seçilen model", poisson_only: "Yalnız Poisson güçleri", elo: "Elo (sıralı lojit)", climatology: "Lig frekansı (bilgisiz)" };
function renderEval(L, ev) {
  if (!ev) { $("#v-dogrulama").innerHTML = `<div class="empty">Sınav raporu yüklenemedi.</div>`; return; }
  const t = ev.periods.test, c = ev.periods.calib;
  const row = (k, s) => `<tr><td>${NAMES[k]}</td><td>${num(s["1x2_logloss"], 4)}</td><td>${num(s["1x2_rps"], 4)}</td><td>${num(s["1x2_brier"], 4)}</td><td>${pct(s["1x2_accuracy"])}</td><td>${num(s["ou25_logloss"], 4)}</td><td>${num(s["btts_logloss"], 4)}</td><td>${num(s["score_logloss"], 3)}</td><td>${s.ht1x2_logloss ? num(s.ht1x2_logloss, 4) : "—"}</td><td>${s.htft_logloss ? num(s.htft_logloss, 3) : "—"}</td></tr>`;
  const tbl = d => `<div class="scroll"><table class="m stack"><thead><tr><th>Model</th><th>1X2 log loss</th><th>RPS</th><th>Brier</th><th>İsabet</th><th>2,5 Ü/A LL</th><th>KG LL</th><th>Skor LL</th><th>İY LL</th><th>İY/MS LL</th></tr></thead><tbody>${Object.keys(NAMES).map(k => row(k, d[k])).join("")}</tbody></table></div>`;
  const lv = ev.live.test, lc = ev.live_minutes_test_cur_season;
  const lvRows = Object.entries(lv).concat(Object.entries(lc).filter(([m]) => !["0", "45"].includes(m)).map(([m, v]) => [m + "*", v])).filter(([, v]) => v.model.n)
    .map(([m, v]) => `<tr><td>${m}'</td><td>${v.model.n}</td><td>${num(v.model.logloss, 3)}</td><td>${num(v.prematch.logloss, 3)}</td><td>${num(v.naive.logloss, 3)}</td></tr>`).join("");
  const pr = L.prospective;
  const sel = ev.selection, hy = L.hyper;
  const q = ev.data_quality.seasons;
  $("#v-dogrulama").innerHTML = `
   <h2>Model gerçek tahmin koşullarında nasıl çalıştı?</h2>
   <p class="note">Her tahmin yalnızca o haftadan önceki verilerle eğitilen modelle yapıldı (haftalık yeniden eğitim). Hiperparametreler ${esc(sel.periods.select.join(" → "))} döneminde seçildi; kalibrasyon ${esc(c.range.join(" → "))}, son sınav ${esc(t.range.join(" → "))} dönemindedir. Log loss ve Brier/RPS ne kadar düşükse o kadar iyi.</p>
   <div class="kpis">
    <div class="kpi"><div class="n">${t.model.n}</div><div class="l">son sınav maç sayısı</div></div>
    <div class="kpi"><div class="n">${num(t.model["1x2_logloss"], 3)}</div><div class="l">model 1X2 log loss (Elo ${num(t.elo["1x2_logloss"], 3)}, lig frekansı ${num(t.climatology["1x2_logloss"], 3)})</div></div>
    <div class="kpi"><div class="n">${pct(t.model["1x2_accuracy"])}</div><div class="l">en olası sonucun tutma oranı</div></div>
    <div class="kpi"><div class="n">${pr.resolved || 0}</div><div class="l">sonuçtan önce kaydedilmiş ve sonuçlanmış tahmin (${pr.logged || 0} kayıt)</div></div>
   </div>
   <h3>Son sınav (${esc(t.range.join(" → "))})</h3>${tbl(t)}
   <p class="note">Tarihi yaklaşık maç oranı: ${pct(t.date_approx_share)} (Wikipedia'dan tamamlanan maçların tarihi fikstürdeki planlanan tarihtir). Sızıntı kontrolü: ${t.leakage_check.max_train_date_lt_block_start ? "geçti" : "BAŞARISIZ"} (${t.leakage_check.n} tahmin).</p>
   <h3>Kalibrasyon dönemi (${esc(c.range.join(" → "))})</h3>${tbl(c)}
   <h3>Kalibrasyon eğrisi (son sınav)</h3>
   <div class="legend"><span><i style="background:var(--h)"></i>Ev kazanır</span><span><i style="background:var(--d)"></i>Beraberlik</span><span><i style="background:var(--a)"></i>Dep. kazanır</span><span>Köşegen = mükemmel kalibrasyon; nokta büyüklüğü = maç sayısı</span></div>
   <div class="fig" style="max-width:560px"><svg id="cal" role="img" aria-label="Tahmin edilen ve gerçekleşen oranlar"></svg></div>
   <p class="note">Beklenen kalibrasyon hatası (ECE): ${Object.entries(t.calibration).map(([k, v]) => `${k === "OU2.5" ? "2,5 Ü/A" : (k === "BTTS" ? "KG" : k)} ${num(v.ece, 3)}`).join(" · ")}. 1X2 sıcaklık ölçeklemesi (T=${num(ev.temperature.T, 2)}) kalibrasyon döneminde ${num(ev.temperature.calib_logloss_before, 4)} → ${num(ev.temperature.calib_logloss_after, 4)}, son sınavda ${num(ev.temperature.test_effect.test_logloss_before, 4)} → ${num(ev.temperature.test_effect.test_logloss_after, 4)} verdi; uygulanmadı: ${esc(ev.temperature.reason)}</p>
   <h3>Canlı model sınavı (tarihsel yeniden oynatma, son sınav dönemi)</h3>
   <div class="scroll"><table class="m"><thead><tr><th>Dakika</th><th>n</th><th>Canlı model</th><th>Maç önü tahmin</th><th>Skora koşullu frekans</th></tr></thead><tbody>${lvRows}</tbody></table></div>
   <p class="note">1X2 log loss. 45' tüm devre skorlu maçlarda; * işaretli dakikalar yalnızca gol dakikası kayıtlı ${lc["15"]?.model.n || 0} maçtadır (küçük örnek). Gerçek canlı veri gecikmesi bu sınavda ölçülmez.</p>
   <h3>Sonuçtan önce kaydedilen tahminler (ileriye dönük sınav)</h3>
   <p>${pr.resolved ? `${pr.resolved} maç sonuçlandı: 1X2 log loss ${num(pr["1x2_logloss"], 4)}, isabet ${pct(pr["1x2_accuracy"])}.` : `Henüz sonuçlanmış kayıtlı tahmin yok. İlk kayıt: ${fdt(pr.first_logged_at)}; ${pr.matches_with_prediction || 0} maç için başlama saatinden önce tahmin kaydedildi. Sonuçlar geldikçe bu bölüm dolacak.`}</p>
   <h3>Seçilen model</h3>
   <table class="m"><tbody>
    <tr><td>Zaman sönümü ξ (yarı ömür)</td><td>${hy.xi} / gün (${hy.xi ? Math.round(Math.log(2) / hy.xi) + " gün" : "sönüm yok"})</td></tr>
    <tr><td>Elo→gol bileşeninin ağırlığı α</td><td>${hy.alpha} ${hy.alpha === 1 ? "(yalnız Elo tabanlı gol modeli)" : hy.alpha === 0 ? "(yalnız Poisson hücum/savunma)" : "(harman)"}</td></tr>
    <tr><td>Ridge cezası</td><td>${hy.ridge}</td></tr>
    <tr><td>Lige yeni gelen takım ofseti</td><td>${hy.newcomer ? "açık" : "kapalı"}</td></tr>
    <tr><td>Dixon–Coles düşük skor düzeltmesi</td><td>${hy.dc ? "açık" : "kapalı (seçim döneminde ölçülebilir kazanç yok)"}</td></tr>
    <tr><td>Yarı yapısı (son eğitim)</td><td>ilk yarı payı ev ${pct(L.half.phi_h)}, dep ${pct(L.half.phi_a)}; 2. yarı çarpanları ev [önde ${num(L.half.k_h[0])}, eşit ${num(L.half.k_h[1])}, geride ${num(L.half.k_h[2])}]</td></tr>
    <tr><td>Seçim ölçütü</td><td>${esc(sel.criterion)}</td></tr></tbody></table>
   <h3>Veri kalitesi</h3>
   <div class="scroll"><table class="m stack"><thead><tr><th>Sezon</th><th>Fikstür</th><th>Oynanan</th><th>Devre skoru</th><th>Wikipedia'dan</th><th>Çapraz kontrol</th><th>Çözülmemiş</th></tr></thead><tbody>
    ${Object.entries(q).map(([s, v]) => `<tr><td>${s}</td><td>${v.fixtures}</td><td>${v.played_total}</td><td>${v.ht_available}</td><td>${v.filled_from_wikipedia || 0}</td><td>${v.crosscheck_agree != null ? `${v.crosscheck_agree} uyumlu / ${v.crosscheck_mismatch} uyumsuz` : "—"}</td><td>${v.unresolved_past_fixtures}</td></tr>`).join("")}</tbody></table></div>`;
  drawCal(t.calibration);
}
let calObs = null;
function drawCal(cal) {
  const svg = $("#cal");
  const draw = () => {
    const W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
    const p = { l: 40, r: 12, t: 10, b: 32 }, X = v => p.l + (W - p.l - p.r) * v, Y = v => p.t + (H - p.t - p.b) * (1 - v);
    let s = [0, .2, .4, .6, .8, 1].map(v => `<line x1="${X(0)}" x2="${X(1)}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${p.l - 6}" y="${Y(v) + 4}" font-size="11" text-anchor="end" fill="var(--mute)">${v * 100}</text><text x="${X(v)}" y="${H - 14}" font-size="11" text-anchor="middle" fill="var(--mute)">${v * 100}</text>`).join("");
    s += `<line x1="${X(0)}" y1="${Y(0)}" x2="${X(1)}" y2="${Y(1)}" stroke="var(--mute)" stroke-dasharray="4 4"/>`;
    s += `<text x="${X(.5)}" y="${H - 1}" font-size="11" text-anchor="middle" fill="var(--mute)">Tahmin edilen (%)</text>`;
    for (const [k, c] of [["H", "var(--h)"], ["D", "var(--d)"], ["A", "var(--a)"]]) {
      const b = cal[k].bins;
      s += `<path d="${b.map((r, i) => `${i ? "L" : "M"}${X(r.pred)},${Y(r.obs)}`).join("")}" fill="none" stroke="${c}" stroke-width="1.5"/>`;
      s += b.map(r => `<circle cx="${X(r.pred)}" cy="${Y(r.obs)}" r="${2 + Math.sqrt(r.n) / 2}" fill="${c}" fill-opacity=".8"><title>${k}: tahmin ${pct(r.pred)}, gerçekleşen ${pct(r.obs)}, n=${r.n}</title></circle>`).join("");
    }
    svg.innerHTML = s;
  };
  if (calObs) calObs.disconnect();
  calObs = new ResizeObserver(draw); calObs.observe(svg);
}

function renderTable(L) {
  const st = L.standings;
  $("#v-puan").innerHTML = `<h2>${esc(L.name)} puan durumu</h2><p class="note">Kaynak verisinden hesaplanmıştır (son sonuç ${L.freshness.last_result_date ? fdate(L.freshness.last_result_date) : "—"}). Hükmen sonuçlar ve puan silme cezaları yansımamış olabilir; resmî tablo değildir.</p>
  <div class="scroll"><table class="m"><thead><tr><th>#</th><th>Takım</th><th>O</th><th>G</th><th>B</th><th>M</th><th>A</th><th>Y</th><th>Av</th><th>P</th><th>Son 5</th></tr></thead><tbody>
  ${st.map((r, i) => `<tr><td>${i + 1}</td><td style="text-align:left">${esc(r.team)}</td><td>${r.p}</td><td>${r.w}</td><td>${r.d}</td><td>${r.l}</td><td>${r.gf}</td><td>${r.ga}</td><td>${r.gf - r.ga}</td><td><b>${r.pts}</b></td><td>${esc(r.form)}</td></tr>`).join("")}</tbody></table></div>`;
}

function renderSources(L) {
  const src = L.freshness.sources || [];
  const uniq = []; const seen = new Set();
  for (const s of src) { const k = s.source + (s.season || "") + (s.url || ""); if (!seen.has(k)) { seen.add(k); uniq.push(s); } }
  const of = uniq.filter(s => s.source === "openfootball/europe");
  const wp = uniq.filter(s => (s.source || "").startsWith("Wikipedia"));
  $("#v-kaynaklar").innerHTML = `<div class="two" style="margin-top:0"><section>
   <h2>Veri kaynakları</h2>
   <p><b>OpenFootball (football.db)</b> — CC0 1.0 kamu malı. Geçmiş sezonlar, fikstür tarihleri, devre skorları ve (güncel sezonun ilk haftalarında) gol dakikaları. ${of.length} dosya; en son güncelleme: ${fdt(of.map(s => s.source_updated_at).filter(Boolean).sort().slice(-1)[0])}. Otomatik güncellemesi durduğu için güncel sonuçlar ikinci kaynaktan tamamlanır.</p>
   <p><b>Wikipedia (İngilizce) sezon sayfalarındaki sonuç matrisi</b> — metin CC BY-SA 4.0; maç skorları olgusal veridir. Yalnızca OpenFootball'da sonucu eksik maçlar için kullanılır; çakışan maçlarda iki kaynak karşılaştırılır, uyuşmazlık %2'yi aşarsa Wikipedia o sezon kullanılmaz. Matris tarih ve devre skoru içermez: bu maçların tarihi fikstürdeki planlanan tarihtir.</p>
   <ul class="note">${wp.map(s => `<li>${esc(s.page || "")}: sayfa güncelleme “${esc(s.page_update_field || "?")}”, revizyon ${fdt(s.source_updated_at)}, alındı ${fdt(s.fetched_at)} — <a href="${esc(s.url)}" rel="noopener">kaynak revizyonu</a></li>`).join("")}</ul>
   <p class="note"><b>Kullanılmayanlar:</b> Football-Data.co.uk (koşulları otomatik/bot kullanımını ve ticari/AI ürünlerini dışlıyor), API-Football ve benzeri anahtarlı servisler (hesap gerektirir, yayın lisansı vermez), canlı skor siteleri (izinli değil).</p>
  </section><section>
   <h2>Kapsam ve sınırlar</h2>
   <p><b>Etkin ligler:</b> ${S.idx.leagues.map(l => `${esc(l.name)} (${l.status === "ok" ? "yayında" : "kapalı"})`).join(", ")}. Süper Lig önceliklidir.</p>
   <p><b>Kapsam dışı:</b></p><ul>${S.idx.disabled.map(d => `<li><b>${esc(d.name)}:</b> ${esc(d.reason)}</li>`).join("")}
    <li><b>Korner, kart, şut, oyuncu olayları:</b> izinli ve tarihçeli veri yok; tahmin üretilmez.</li>
    <li><b>Kadro, sakatlık, oran ve xG:</b> izinli tarihçeli veri yok; modele girmez, katkıları ölçülemedi.</li>
    <li><b>Gerçek canlı akış:</b> izinli ücretsiz kaynak yok; canlı hesap manuel giriş ve tarihsel yeniden oynatma ile çalışır.</li></ul>
   <p class="note">Olasılıklar istatistiksel tahmindir; tek maçta her sonuç mümkündür. Bu araç bahis tavsiyesi vermez ve para işlemi yapmaz.</p>
  </section></div>`;
}

$("#tabs").onclick = e => { const b = e.target.closest("button"); if (b) location.hash = b.dataset.tab; };
addEventListener("hashchange", route);
boot();
}
