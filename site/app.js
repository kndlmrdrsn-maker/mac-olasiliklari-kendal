{
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = x => x == null || isNaN(x) ? "—" : (x < 0.005 ? "<%1" : (x < 0.095 ? "%" + (Math.round(x * 1000) / 10).toString().replace(".", ",") : "%" + Math.round(x * 100)));
const num = (x, d = 2) => x == null || isNaN(x) ? "—" : Number(x).toFixed(d).replace(".", ",");
const MON = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
const WD = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];
const fdate = iso => { const [y, m, d] = iso.slice(0, 10).split("-").map(Number); const dt = new Date(y, m - 1, d); return `${WD[dt.getDay()]} ${d} ${MON[m - 1]} ${y}`; };
const fdt = iso => { if (!iso) return "—"; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString("tr-TR", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); };
const ftime = iso => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }); };
const daysAgo = iso => Math.floor((Date.now() - new Date(iso).getTime()) / 864e5);
const fold = s => String(s || "").toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ı/g, "i");
const S = { idx: null, fx: [], C: {}, EV: {}, tab: "maclar", sel: null, f: { q: "", country: "", comp: "", day: "" } };
const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
const KIND = { league: "Lig", cup: "Kupa", intl: "Millî maç" };
const fileOf = (kind, comp) => kind === "league" ? `league_${comp}` : (kind === "cup" ? "cups" : comp);
const evalOf = (kind, comp) => kind === "league" ? `eval_${comp}` : (kind === "cup" ? "eval_cups" : `eval_${comp}`);

async function getJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(path + " → HTTP " + r.status);
  return r.json();
}
async function comp(file) {
  if (!(file in S.C)) { try { S.C[file] = await getJSON(`data/${file}.json`); } catch (e) { S.C[file] = null; } }
  return S.C[file];
}
async function evalf(file) {
  if (!(file in S.EV)) { try { S.EV[file] = await getJSON(`data/${file}.json`); } catch (e) { S.EV[file] = null; } }
  return S.EV[file];
}
function outage(msg) {
  $("#global-alert").innerHTML = `<div class="alert" role="alert"><b>Geçici kesinti.</b> ${esc(msg)} <button id="retry" class="badge">Yeniden dene</button></div>`;
  $("#retry").onclick = () => { $("#global-alert").innerHTML = ""; boot(); };
}

async function boot() {
  try { [S.idx, S.fxd] = await Promise.all([getJSON("data/index.json"), getJSON("data/fixtures.json")]); }
  catch (e) { outage("Veri dizini yüklenemedi (" + e.message + ")."); $("#fresh").textContent = "Veri yüklenemedi"; return; }
  S.fx = S.fxd.fixtures;
  const live = S.idx.competitions.filter(c => c.status === "ok");
  const built = daysAgo(S.idx.generated_at);
  let t = `Hesaplama: ${fdt(S.idx.generated_at)} · Yayında ${live.length} yarışma · Önümüzdeki 21 günde ${S.fx.filter(f => f.p).length} analizli maç`;
  if (built > 2) t += `<br><b>Uyarı:</b> veriler ${built} gündür güncellenmedi; son maçlar olasılıklara yansımamış olabilir.`;
  const down = S.idx.competitions.filter(c => c.status === "outage");
  if (down.length) t += `<br>Kaynağa ulaşılamayan: ${down.map(c => esc(c.name)).join(", ")}`;
  $("#fresh").innerHTML = t;
  $("#fresh").classList.toggle("warn", built > 2);
  const f = store.get("foam.f"); if (f) try { Object.assign(S.f, JSON.parse(f), { q: "" }); } catch (e) {}
  wireFilters();
  route();
}

function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h.startsWith("m-")) { S.tab = "maclar"; S.sel = h.slice(2); }
  else if (h.startsWith("dogrulama-")) { S.tab = "dogrulama"; S.evSel = h.slice(10); }
  else if (h.startsWith("puan-")) { S.tab = "puan"; S.ptSel = h.slice(5); }
  else if (["maclar", "hesap", "canli", "dogrulama", "puan", "kapsam"].includes(h)) S.tab = h;
  document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === S.tab));
  ["maclar", "hesap", "canli", "dogrulama", "puan", "kapsam"].forEach(t => $("#v-" + t).classList.toggle("hide", t !== S.tab));
  if (S.tab === "maclar") renderList();
  if (S.tab === "hesap") renderCalc();
  if (S.tab === "canli") renderLive();
  if (S.tab === "dogrulama") renderEvalTab();
  if (S.tab === "puan") renderTableTab();
  if (S.tab === "kapsam") renderCoverage();
}

/* ---------------- maç listesi ---------------- */
function opts(sel, items, cur, all) {
  sel.innerHTML = `<option value="">${all}</option>` + items.map(([v, l]) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(l)}</option>`).join("");
}
function wireFilters() {
  const save = () => store.set("foam.f", JSON.stringify({ country: S.f.country, comp: S.f.comp, day: S.f.day }));
  $("#q").oninput = () => { S.f.q = $("#q").value; renderList(); };
  $("#f-country").onchange = () => { S.f.country = $("#f-country").value; S.f.comp = ""; save(); renderList(); };
  $("#f-comp").onchange = () => { S.f.comp = $("#f-comp").value; save(); renderList(); };
  $("#f-day").onchange = () => { S.f.day = $("#f-day").value; save(); renderList(); };
}
function filtered() {
  const q = fold(S.f.q.trim());
  return S.fx.filter(f => (!S.f.country || f.country === S.f.country) && (!S.f.comp || f.comp === S.f.comp) &&
    (!S.f.day || f.date === S.f.day) && (!q || fold(f.home).includes(q) || fold(f.away).includes(q)));
}
function compLabel(f) { return f.kind === "intl" ? (f.round || "Millî maç") : f.comp_name; }

function renderList() {
  const countries = [...new Set(S.fx.map(f => f.country))].sort((a, b) => a === "Türkiye" ? -1 : b === "Türkiye" ? 1 : a.localeCompare(b, "tr"));
  if (S.f.country && !countries.includes(S.f.country)) S.f.country = "";
  opts($("#f-country"), countries.map(c => [c, c]), S.f.country, "Tüm ülkeler");
  const comps = new Map(); S.fx.filter(f => !S.f.country || f.country === S.f.country).forEach(f => comps.set(f.comp, `${f.country} · ${f.comp_name}`));
  if (S.f.comp && !comps.has(S.f.comp)) S.f.comp = "";
  opts($("#f-comp"), [...comps].sort((a, b) => a[1].localeCompare(b[1], "tr")), S.f.comp, "Tüm turnuvalar");
  const days = [...new Set(S.fx.map(f => f.date))].sort();
  if (S.f.day && !days.includes(S.f.day)) S.f.day = "";
  opts($("#f-day"), days.map(d => [d, fdate(d)]), S.f.day, "Tüm günler");
  if ($("#q").value !== S.f.q) $("#q").value = S.f.q;
  const fx = filtered();
  if (!fx.length) {
    $("#fixtures").innerHTML = `<div class="empty">${S.fx.length ? "Aramanıza uyan maç yok." : "Önümüzdeki 21 gün için kapsadığımız yarışmalarda maç bulunamadı."}</div>`;
    $("#detail").innerHTML = ""; return;
  }
  let html = "", lastDay = "", lastGrp = "";
  for (const f of fx) {
    if (f.date !== lastDay) { html += `<div class="day">${esc(fdate(f.date))}</div>`; lastDay = f.date; lastGrp = ""; }
    const grp = `${f.country} · ${compLabel(f)}`;
    if (grp !== lastGrp) { html += `<div class="grp">${esc(grp)}</div>`; lastGrp = grp; }
    const key = `${f.comp}~${f.id}`;
    const when = f.time && f.kickoff_utc ? ftime(f.kickoff_utc) : "";
    html += `<button class="fx${f.p ? "" : " off"}" data-k="${esc(key)}" aria-current="${key === S.sel}">
      <div class="t"><span>${esc(f.home)}</span><span class="tm">${esc(when)}</span><span>${esc(f.away)}</span></div>
      ${f.p ? `<div class="bar" aria-hidden="true"><i class="H" style="width:${f.p[0] * 100}%"></i><i class="D" style="width:${f.p[1] * 100}%"></i><i class="A" style="width:${f.p[2] * 100}%"></i></div>
      <div class="p"><span>1 ${pct(f.p[0])}</span><span>X ${pct(f.p[1])}</span><span>2 ${pct(f.p[2])}</span></div>`
      : `<div class="p"><span>Analiz yok: veri yetersiz</span></div>`}</button>`;
  }
  $("#fixtures").innerHTML = html;
  $("#fixtures").onclick = e => { const b = e.target.closest(".fx"); if (b) { S.jump = innerWidth <= 900; location.hash = "m-" + b.dataset.k; } };
  const cur = fx.find(f => `${f.comp}~${f.id}` === S.sel) || fx.find(f => f.p) || fx[0];
  S.sel = `${cur.comp}~${cur.id}`;
  document.querySelectorAll(".fx").forEach(b => b.setAttribute("aria-current", b.dataset.k === S.sel));
  showFixture(cur);
}

async function showFixture(lf) {
  const C = await comp(fileOf(lf.kind, lf.comp));
  const ev = await evalf(evalOf(lf.kind, lf.comp));
  if (`${lf.comp}~${lf.id}` !== S.sel) return;
  const f = C && C.fixtures.find(x => x.id === lf.id);
  if (!C || !f) { $("#detail").innerHTML = `<div class="empty">Maç ayrıntısı yüklenemedi.</div>`; return; }
  const meta = `${esc(lf.country)} · ${esc(compLabel(lf))}${f.round && lf.kind !== "intl" ? " · " + esc(f.round) : ""} · ${f.time_known && f.kickoff_utc ? fdt(f.kickoff_utc) : fdate(f.date) + " · saat açıklanmadı"}`;
  if (!f.markets) {
    $("#detail").innerHTML = `<article class="card"><div class="match-h"><div class="tm">${esc(f.home)}</div><div class="vs">ev · dep</div><div class="tm r">${esc(f.away)}</div></div>
      <div class="meta">${meta}</div><div class="alert" style="margin-top:14px"><b>Bu maç için olasılık hesaplanmadı.</b> ${esc(f.insufficient || "Veri yetersiz.")} Tahmin uydurulmaz.</div>
      ${f.dossier ? `<div class="secs">${sec("Maç dosyası: form, geçmiş, puan durumu", `<p class="alert">Puan tablosu ve form, kaynaktaki son kayıtlı sonuca kadardır; sonraki maçlar eksik olabilir.</p>` + dossierHtml(f.dossier, esc(f.home), esc(f.away)), true)}</div>` : ""}</article>`;
    return;
  }
  let extra = lf.kind === "league" ? `Son sonuç: ${C.freshness.last_result_date ? fdate(C.freshness.last_result_date) : "—"}` : "";
  if (f.time_source === "openligadb") extra += " · Başlama saati: OpenLigaDB (ODbL)";
  if (C.outage) extra += ` · Kaynak kesintisi: son sağlıklı veri ${fdt(C.outage.last_ok_at)}`;
  renderAnalysis($("#detail"), {
    home: f.home, away: f.away, m: f.markets, explain: f.explain, ev, kind: lf.kind,
    meta: `${meta} · Tahmin: ${fdt(f.predicted_at)}${extra ? " · " + extra : ""}`,
    model: f.model_version, scorers: lf.kind === "intl" ? scorersFor(C, f) : null, liveKey: `${lf.comp}~${lf.id}`, dossier: f.dossier,
  });
  if (S.jump) { S.jump = false; $("#detail").scrollIntoView({ block: "start" }); }
}

/* ---------------- analiz ekranı (maç ve hesaplayıcı ortak) ---------------- */
const MKEY = { "1x2": "1x2_logloss", ou: "ou25_logloss", btts: "btts_logloss", score: "score_logloss", ht: "ht1x2_logloss", htft: "htft_logloss" };
function badge(ev, k) {
  if (!ev || !ev.periods || !ev.periods.test) return `<span class="badge">sınanmadı</span>`;
  const t = ev.periods.test, m = t.model && t.model[MKEY[k]], c = t.climatology && t.climatology[MKEY[k]];
  if (m == null || c == null) return `<span class="badge">ayrıca sınanmadı</span>`;
  return m < c ? `<span class="badge ok" title="Son sınav log loss: model ${m}, frekans ${c}">sınavda ortalamadan iyi</span>`
    : `<span class="badge bad" title="Son sınav log loss: model ${m}, frekans ${c}">sınavda ortalamayı geçemedi</span>`;
}
function heat(p, max) { const a = Math.min(1, p / max); return `rgba(244,247,242,${0.12 + 0.88 * a})`; }
function rowsTbl(rows) { return `<table class="m"><tbody>${rows.map(([a, b]) => `<tr><td>${a}</td><td>${b}</td></tr>`).join("")}</tbody></table>`; }
function bars(items) {
  return `<div class="hb">${items.map(([l, v]) => `<div class="r"><span class="l">${esc(l)}</span><span class="b"><i style="width:${Math.min(100, v * 100)}%"></i></span><span class="v">${pct(v)}</span></div>`).join("")}</div>`;
}
function sec(title, body, open = false) { return `<details class="sec"${open ? " open" : ""}><summary>${title}</summary><div class="in">${body}</div></details>`; }

const OK = `<span class="badge ok">sınavda ortalamadan iyi</span>`, AVG = `<span class="badge">lig ortalaması</span>`;
function eventsHtml(v, H, A, penGoal) {
  if (!v) return `<p class="note">Korner, kart, penaltı ve duran top beklentisi; İngiltere, İspanya, İtalya, Almanya ve Fransa ligleriyle Şampiyonlar, Avrupa ve Konferans Ligi maçları için hesaplanır (maç başına takım istatistiği yalnızca bu yarışmalar için izinli ve ücretsiz kaynakta var). Bu maç için veri yok; değer uydurulmaz.</p>`;
  const r = [];
  let out = "";
  if (v.corners) {
    const k = v.corners;
    out += `<h4>Korner ${OK}</h4><div class="two"><div><table class="m"><thead><tr><th>Toplam korner</th><th>Üst</th><th>Alt</th></tr></thead><tbody>
      ${Object.entries(k.ou).map(([l, o]) => `<tr><td>${l.replace(".", ",")}</td><td>${pct(o.over)}</td><td>${pct(o.under)}</td></tr>`).join("")}</tbody></table></div><div>
      ${rowsTbl([["Beklenen korner", `${H} ${num(k.exp[0], 1)} · ${A} ${num(k.exp[1], 1)}`],
                [`Daha çok korner: ${H} / eşit / ${A}`, `${pct(k.more.H)} / ${pct(k.more.D)} / ${pct(k.more.A)}`],
                [`${H} 4,5 üst korner`, pct(k.team_ou.h["4.5"])], [`${A} 4,5 üst korner`, pct(k.team_ou.a["4.5"])]])}</div></div>`;
  } else if (v.corners_base != null) r.push([`Toplam korner 9,5 üst ${AVG}`, pct(v.corners_base)]);
  if (v.cards) {
    out += `<h4>Sarı kart ${OK}</h4><div class="two"><div><table class="m"><thead><tr><th>Toplam sarı kart</th><th>Üst</th><th>Alt</th></tr></thead><tbody>
      ${Object.entries(v.cards.ou).map(([l, o]) => `<tr><td>${l.replace(".", ",")}</td><td>${pct(o.over)}</td><td>${pct(o.under)}</td></tr>`).join("")}</tbody></table></div><div>
      ${rowsTbl([["Beklenen sarı kart", `${H} ${num(v.cards.exp[0], 1)} · ${A} ${num(v.cards.exp[1], 1)}`]])}</div></div>`;
  } else if (v.cards_base != null) r.push([`Toplam sarı kart 4,5 üst ${AVG}`, pct(v.cards_base)]);
  if (v.red) r.push([`Maçta kırmızı kart çıkar ${v.red.model ? OK : AVG}`, pct(v.red.p)]);
  if (v.pen) r.push([`Maçta penaltı kararı çıkar ${v.pen.model ? OK : AVG}`, pct(v.pen.p)]);
  if (penGoal != null) r.push(["Maçta en az bir penaltı golü", pct(penGoal)]);
  if (v.sp) r.push([`Duran toptan (korner, serbest vuruş) gol olur ${v.sp.model ? OK : AVG}`, pct(v.sp.p)]);
  if (v.sp && v.sp.exp) r.push(["Beklenen duran top golü", `${H} ${num(v.sp.exp[0], 2)} · ${A} ${num(v.sp.exp[1], 2)}`]);
  if (r.length) out += `<h4>Kırmızı kart, penaltı, duran top</h4>` + rowsTbl(r);
  return out + `<p class="note">"Lig ortalaması" yazanlarda takıma özgü model sınavda yarışma ortalamasından iyi çıkmadı; son 365 günün yarışma ortalaması gösterilir. Veri: 11footy (CC BY-NC 4.0), ${fdate(v.data_until)} tarihine kadar oynanan maçlar.</p>`;
}

function renderAnalysis(el, c) {
  const m = c.m, x = m["1x2"], e = m.extras || {}, H = esc(c.home), A = esc(c.away);
  const top = m.scores[0];
  const grid = m.score_grid, gmax = Math.max(...grid.flat());
  const sg = `<div class="pitch"><div class="cap"><span>${H} golü ↓ / ${A} golü →</span><span>Diğer skorlar ${pct(m.score_other)}</span></div>
    <table><thead><tr><th></th>${grid[0].map((_, j) => `<th>${j}</th>`).join("")}</tr></thead><tbody>
    ${grid.map((r, i) => `<tr><th>${i}</th>${r.map(v => `<td style="background:${heat(v, gmax)}">${v >= 0.005 ? Math.round(v * 100) : ""}</td>`).join("")}</tr>`).join("")}
    </tbody></table></div>`;
  const xgH = m.xg.H, xgA = m.xg.A;
  const quick = `<div class="quick">
    <div><b>${num(xgH, 1)} – ${num(xgA, 1)}</b><span>beklenen gol</span></div>
    <div><b>${top.h}-${top.a}</b><span>en olası skor (${pct(top.p)})</span></div>
    <div><b>${pct(m.ou["2.5"].over)}</b><span>2,5 üst</span></div>
    <div><b>${pct(m.btts.yes)}</b><span>karşılıklı gol</span></div></div>`;
  let s = "";
  s += sec(`Maç sonucu ${badge(c.ev, "1x2")}`, rowsTbl([[`${H} kazanır`, pct(x.H)], ["Beraberlik", pct(x.D)], [`${A} kazanır`, pct(x.A)]]), true);
  s += sec("İlk yarı ve ikinci yarı", `<div class="two"><div>
    <table class="m"><thead><tr><th></th><th>1</th><th>X</th><th>2</th></tr></thead><tbody>
      <tr><td>İlk yarı sonucu ${badge(c.ev, "ht")}</td><td>${pct(m.ht_1x2.H)}</td><td>${pct(m.ht_1x2.D)}</td><td>${pct(m.ht_1x2.A)}</td></tr>
      <tr><td>İkinci yarı sonucu</td><td>${pct(m.h2_1x2.H)}</td><td>${pct(m.h2_1x2.D)}</td><td>${pct(m.h2_1x2.A)}</td></tr></tbody></table>
    </div><div><table class="m"><thead><tr><th>Yarıda gol üst</th><th>0,5</th><th>1,5</th></tr></thead><tbody>
      <tr><td>İlk yarı</td>${["0.5", "1.5"].map(l => `<td>${pct(m.ht_ou[l])}</td>`).join("")}</tr>
      <tr><td>İkinci yarı</td>${["0.5", "1.5"].map(l => `<td>${pct(m.h2_ou[l])}</td>`).join("")}</tr></tbody></table></div></div>`);
  s += sec("Gol alt/üst ve karşılıklı gol", `<div class="two"><div>
    <table class="m"><thead><tr><th>Toplam gol</th><th>Üst</th><th>Alt</th></tr></thead><tbody>${Object.entries(m.ou).map(([l, v]) => `<tr><td>${l.replace(".", ",")} ${l === "2.5" ? badge(c.ev, "ou") : ""}</td><td>${pct(v.over)}</td><td>${pct(v.under)}</td></tr>`).join("")}</tbody></table>
    </div><div><table class="m"><tbody><tr><td>Karşılıklı gol var ${badge(c.ev, "btts")}</td><td>${pct(m.btts.yes)}</td></tr><tr><td>Karşılıklı gol yok</td><td>${pct(m.btts.no)}</td></tr></tbody></table>
    </div></div><p class="note">Beklenen gol: ${H} ${num(xgH, 2)}, ${A} ${num(xgA, 2)}.</p>`);
  s += sec(`Olası skorlar ${badge(c.ev, "score")}`, `<div class="two"><div>${sg}</div><div>
    ${rowsTbl(m.scores.slice(0, 8).map(t => [`${H} ${t.h}-${t.a} ${A}`, pct(t.p)]))}</div></div>
    <p class="note">Tek bir skorun olasılığı düşüktür; ızgara olası sonuçların dağılımını gösterir.</p>`);
  s += sec("Korner, kart, penaltı, duran top", eventsHtml(m.events, H, A, e.penalty_goal));
  if (c.dossier) s += sec("Maç dosyası: form, geçmiş, puan durumu, kadro", dossierHtml(c.dossier, H, A));
  el.innerHTML = `<article class="card">
    <div class="match-h"><div class="tm">${H}</div><div class="vs">ev · dep</div><div class="tm r">${A}</div></div>
    <div class="meta">${c.meta}</div>
    <div class="big" role="img" aria-label="${H} ${pct(x.H)}, beraberlik ${pct(x.D)}, ${A} ${pct(x.A)}">
      <div style="background:var(--h)"><div class="n">${pct(x.H)}</div><div class="l">${H} kazanır</div></div>
      <div style="background:var(--d)"><div class="n">${pct(x.D)}</div><div class="l">Beraberlik</div></div>
      <div style="background:var(--a)"><div class="n">${pct(x.A)}</div><div class="l">${A} kazanır</div></div></div>
    ${quick}
    ${c.explain && c.explain.length ? `<ul class="explain">${c.explain.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
    <div class="secs">${s}</div>
    <p class="note">${c.liveKey ? `<a href="#canli" data-live="${esc(c.liveKey)}">Bu maçı canlı hesaplayıcıda aç</a> · ` : ""}Model: ${esc(c.model || "")}. Tüm olasılıklar aynı ortak skor dağılımından türetilir; birbirleriyle tutarlıdır.</p>
  </article>`;
  el.querySelectorAll("[data-live]").forEach(a => a.onclick = () => { S.liveSel = a.dataset.live; });
}

/* ---------------- maç dosyası ---------------- */
function dossierHtml(d, H, A) {
  const h = d.home, a = d.away;
  const rec = s => s ? `${s.w}G ${s.d}B ${s.l}M` : "—";
  const of = (s, k) => s ? `${s[k]}/${s.n}` : "—";
  const gg = s => s ? `${num(s.gf, 1)} – ${num(s.ga, 1)}` : "—";
  const tb = t => t.table ? `${t.table.pos}. / ${t.table.n} · ${t.table.pts} puan (${t.table.p} maç)` : "—";
  const rest = t => t.sched && t.sched.rest != null ? `${t.sched.rest} gün (${esc(t.sched.prev_comp)})` : "—";
  const nxt = t => t.sched && t.sched.next_days != null ? `${t.sched.next_days} gün sonra: ${esc(t.sched.next_opp)} (${esc(t.sched.next_comp)})` : "—";
  const rows = [
    ["Puan durumu", tb(h), tb(a)],
    ["Hedef / konum", h.table ? esc(h.table.goal) : "—", a.table ? esc(a.table.goal) : "—"],
    ["Son 10 maç", rec(h.last), rec(a.last)],
    ["Son 10 maçta gol (attı – yedi)", gg(h.last), gg(a.last)],
    [`İç sahada / deplasmanda son ${Math.max(h.venue ? h.venue.n : 0, a.venue ? a.venue.n : 0)}`, `${rec(h.venue)} (iç saha)`, `${rec(a.venue)} (deplasman)`],
    ["2,5 üst biten (son 10)", of(h.last, "o25"), of(a.last, "o25")],
    ["Karşılıklı gol olan (son 10)", of(h.last, "btts"), of(a.last, "btts")],
    ["Gol yemediği (son 10)", of(h.last, "cs"), of(a.last, "cs")],
    ["Gol atamadığı (son 10)", of(h.last, "fts"), of(a.last, "fts")],
    ["Seri", esc(h.streak || "—"), esc(a.streak || "—")],
    ["Dinlenme (önceki maçtan bu yana)", rest(h), rest(a)],
    ["Son 14 günde oynadığı maç", h.sched ? h.sched.n14 : "—", a.sched ? a.sched.n14 : "—"],
    ["Sonraki maçı", nxt(h), nxt(a)],
  ];
  let o = `<div class="scroll"><table class="m dos"><thead><tr><th></th><th>${H}</th><th>${A}</th></tr></thead><tbody>
    ${rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join("")}</tbody></table></div>`;
  const RC = { G: "w", B: "d", M: "l" };
  const form = (t, name) => !t.form.length ? `<p class="note">${name}: kayıtlı maç yok.</p>` :
    `<table class="m form"><thead><tr><th>${name} · son ${t.form.length} maç</th><th></th><th></th></tr></thead><tbody>${t.form.map(r => {
      const res = r[4] > r[5] ? "G" : r[4] === r[5] ? "B" : "M";
      return `<tr><td><span class="rs ${RC[res]}">${res}</span> ${esc(r[3])} <span class="note">(${r[2] === "E" ? "iç saha" : "deplasman"} · ${esc(r[1])})</span></td><td>${r[4]}-${r[5]}</td><td class="note">${fdate(r[0])}</td></tr>`; }).join("")}</tbody></table>`;
  o += `<h4>Son maçlar (bütün kulvarlar)</h4><div class="two"><div class="scroll">${form(h, H)}</div><div class="scroll">${form(a, A)}</div></div>`;
  if (d.h2h) {
    o += `<h4>Aralarındaki maçlar</h4><p>Son ${d.h2h.shown.length} maçta ${H} ${d.h2h.w} galibiyet, ${d.h2h.d} beraberlik, ${d.h2h.l} mağlubiyet${d.h2h.n > d.h2h.shown.length ? ` (kayıtlı toplam ${d.h2h.n} maç)` : ""}.</p>
      <div class="scroll"><table class="m"><tbody>${d.h2h.shown.map(r => `<tr><td>${esc(r[2])} ${r[3]}-${r[4]} ${esc(r[5])} <span class="note">(${esc(r[1])})</span></td><td class="note">${fdate(r[0])}</td></tr>`).join("")}</tbody></table></div>`;
  } else o += `<h4>Aralarındaki maçlar</h4><p class="note">Kayıtlı karşılaşma yok.</p>`;
  const q = d.squad;
  if (q) {
    const st = (x, k, f) => x.style && x.style[k] != null ? f(x.style[k]) : "—";
    const n1 = v => num(v, 1), n2 = v => num(v, 2);
    o += `<h4>Oyun ve kadro (5 büyük lig / UEFA, kaynak 11footy, veri ${fdate(q.data_until)} tarihine kadar)</h4>
      <div class="scroll"><table class="m"><thead><tr><th>Lig maçı başına (son ${q.home.style ? q.home.style.n : "—"} / ${q.away.style ? q.away.style.n : "—"} maç)</th><th>${H}</th><th>${A}</th></tr></thead><tbody>
      <tr><td>xG (gol beklentisi): lehine – aleyhine</td><td>${st(q.home, "xg_for", n2)} – ${st(q.home, "xg_against", n2)}</td><td>${st(q.away, "xg_for", n2)} – ${st(q.away, "xg_against", n2)}</td></tr>
      <tr><td>Şut: lehine – aleyhine</td><td>${st(q.home, "sh_for", n1)} – ${st(q.home, "sh_against", n1)}</td><td>${st(q.away, "sh_for", n1)} – ${st(q.away, "sh_against", n1)}</td></tr>
      <tr><td>İsabetli şut: lehine – aleyhine</td><td>${st(q.home, "sot_for", n1)} – ${st(q.home, "sot_against", n1)}</td><td>${st(q.away, "sot_for", n1)} – ${st(q.away, "sot_against", n1)}</td></tr>
      <tr><td>Topa sahip olma</td><td>${st(q.home, "poss", v => "%" + Math.round(v))}</td><td>${st(q.away, "poss", v => "%" + Math.round(v))}</td></tr>
      <tr><td>Son diziliş</td><td>${esc(q.home.formation || "—")}</td><td>${esc(q.away.formation || "—")}</td></tr></tbody></table></div>`;
    const xi = (x, name) => !x.xi || !x.xi.length ? `<p class="note">${name}: kadro verisi yok.</p>` :
      `<table class="m"><thead><tr><th>${name} · en sık ilk 11</th><th>Başladığı</th></tr></thead><tbody>${x.xi.map(p => `<tr><td><span class="note">${esc(p[1])}</span> ${esc(p[0])}</td><td>${p[2]}/${x.xi_matches}</td></tr>`).join("")}</tbody></table>
       ${x.scorers && x.scorers.length ? `<p class="note">Sezonun golcüleri: ${x.scorers.map(s => `${esc(s[0])} ${s[1]} gol${s[2] ? `, ${s[2]} asist` : ""}`).join(" · ")}</p>` : ""}`;
    o += `<div class="two"><div>${xi(q.home, H)}</div><div>${xi(q.away, A)}</div></div>
      <p class="note">İlk 11, veri tarihindeki son 5 lig maçında en çok başlayan oyunculardır; açıklanmış kadro değildir, sakatlık ve ceza bilgisi içermez.</p>`;
  }
  o += `<p class="note">Bu bilgiler kayıtlı sonuçlardan hesaplanır ve maçtan önce bilinenlerle sınırlıdır. Dinlenme süresi ve maç yoğunluğunun tahmine etkisi geçmiş 5452 maçta sınandı; iyileştirmediği için modele eklenmedi. Takım gücü ve form, modelin içinde zaten ölçülüyor.</p>`;
  return o;
}

function scorersFor(C, f) {
  const T = Object.fromEntries((C.teams || []).map(t => [t.name, t]));
  return scorersHtml(T[f.home], T[f.away], f.markets.xg.H, f.markets.xg.A);
}
function scorersHtml(th, ta, lh, la) {
  const part = (t, lam) => !t || !t.scorers || !t.scorers.length ? `<p class="note">${esc(t ? t.name : "")}: yeterli golcü verisi yok.</p>` :
    `<table class="m"><thead><tr><th>${esc(t.name)} oyuncusu</th><th>Gol atar</th><th>Pay</th></tr></thead><tbody>${t.scorers.slice(0, 6).map(p =>
      `<tr><td>${esc(p.player)}</td><td>${pct(1 - Math.exp(-lam * p.share))}</td><td>${pct(p.share)} (${p.goals} gol${p.pen_goals ? `, ${p.pen_goals} penaltı` : ""})</td></tr>`).join("")}</tbody></table>`;
  return `<h4>Golcü beklentisi (oynarsa)</h4><div class="two"><div>${part(th, lh)}</div><div>${part(ta, la)}</div></div>
    <p class="note">Oyuncunun son 4 yılda takımının millî maç gollerindeki payı × takımın bu maçtaki gol beklentisi. Kadroda olup olmayacağı ve oynayacağı süre bilinmez; bu nedenle "oynarsa" varsayımıyla hesaplanır ve ayrıca sınanmadı.</p>`;
}

/* ---------------- hesaplayıcı ---------------- */
async function renderCalc() {
  const [CU, IN] = await Promise.all([comp("cups"), comp("intl")]);
  const mode = S.calcMode || "kulup";
  const T = mode === "kulup" ? (CU ? CU.teams : []) : (IN ? IN.teams : []);
  const lbl = t => mode === "kulup" ? `${t.name} (${t.league || t.country})` : t.name;
  $("#v-hesap").innerHTML = `<h2>Hesaplayıcı</h2>
   <p class="note">Fikstürde olmayan bir eşleşmeyi (kupa eşleşmesi, hazırlık maçı, olası final) hesaplar. ${mode === "kulup" ? "Kulüpler, kapsadığımız liglerin ve Avrupa/yerel kupaların tüm maçlarından kurulan ligler arası güç puanıyla karşılaştırılır. Aynı ligdeki iki takım için Maçlar sekmesindeki fikstür tahmini daha isabetlidir." : "Millî takımlar 1990'dan bu yana tüm millî maçlardan kurulan turnuva ağırlıklı güç puanıyla karşılaştırılır."}</p>
   <div class="seg" role="tablist"><button data-m="kulup" aria-selected="${mode === "kulup"}">Kulüp maçı</button><button data-m="milli" aria-selected="${mode === "milli"}">Millî maç</button></div>
   <div class="filters">
     <label class="grow">Ev sahibi<input id="c-h" list="c-teams" placeholder="Takım seçin" autocomplete="off"></label>
     <label class="grow">Deplasman<input id="c-a" list="c-teams" placeholder="Takım seçin" autocomplete="off"></label>
     <label class="chk"><input type="checkbox" id="c-n"> Tarafsız saha</label>
   </div>
   <datalist id="c-teams">${T.map(t => `<option value="${esc(lbl(t))}"></option>`).join("")}</datalist>
   <div id="c-out"><div class="empty">${T.length ? "İki takım seçin." : "Bu hesaplayıcı için model yayında değil."}</div></div>`;
  $("#v-hesap").querySelectorAll("[data-m]").forEach(b => b.onclick = () => { S.calcMode = b.dataset.m; renderCalc(); });
  const C = mode === "kulup" ? CU : IN;
  const byL = new Map(T.map(t => [lbl(t), t]));
  await evalf(mode === "kulup" ? "eval_cups" : "eval_intl");
  const upd = () => {
    const h = byL.get($("#c-h").value), a = byL.get($("#c-a").value);
    if (!h || !a || h === a || !C || !C.gate.ok) { $("#c-out").innerHTML = `<div class="empty">${C && !C.gate.ok ? "Model son sınavı geçemediği için hesaplayıcı kapalı." : "Listeden iki farklı takım seçin."}</div>`; return; }
    const neutral = $("#c-n").checked;
    const d = (h.R - a.R + (neutral ? 0 : C.hfa)) / 400;
    const [lh, la] = FOAM.eloRates(C.coef, d);
    const m = FOAM.analyze(lh, la, C.half, 0, C.timing, C.pen_share);
    renderAnalysis($("#c-out"), { home: h.name, away: a.name, m, ev: S.EV[mode === "kulup" ? "eval_cups" : "eval_intl"], kind: mode,
      meta: `${neutral ? "Tarafsız saha" : "Ev sahibi avantajı dahil"} · Güç puanı ${Math.round(h.R)} – ${Math.round(a.R)} · Model: ${fdt(C.generated_at)}`,
      explain: [`Güç farkı ${Math.round(h.R - a.R)} puan; ${neutral ? "tarafsız sahada" : `${h.name} evinde`} beklenen goller ${num(lh, 1)} – ${num(la, 1)}.`],
      model: C.model_version, scorers: mode === "milli" ? scorersHtml(h, a, lh, la) : null });
  };
  ["#c-h", "#c-a"].forEach(s => $(s).onchange = upd); $("#c-n").onchange = upd;
}

/* ---------------- canlı ---------------- */
function stepper(id, label, v) { return `<label>${label}<span class="step"><button type="button" data-s="${id}" data-d="-1" aria-label="${label} azalt">−</button><output id="${id}">${v}</output><button type="button" data-s="${id}" data-d="1" aria-label="${label} artır">+</button></span></label>`; }
async function renderLive() {
  const up = S.fx.filter(f => f.p);
  const leagues = S.idx.competitions.filter(c => c.kind === "league" && c.status !== "outage");
  if (!S.liveSel || !up.find(f => `${f.comp}~${f.id}` === S.liveSel)) S.liveSel = up[0] ? `${up[0].comp}~${up[0].id}` : null;
  S.repLg = S.repLg || (leagues.find(l => l.id === "tr1") || leagues[0] || {}).id;
  $("#v-canli").innerHTML = `
  <div class="alert"><b>Gerçek zamanlı veri akışı bağlı değil.</b> İzinli ve ücretsiz bir canlı kaynak bulunmadığı için canlı hesap iki modda çalışır: <b>manuel giriş</b> (dakika ve skoru siz girersiniz) ve <b>tarihsel yeniden oynatma</b> (gol dakikaları kayıtlı geçmiş maçlar). Kırmızı kart, şut ve xG modele girmez.</div>
  <div class="two" style="margin-top:0">
   <section class="card"><h2>Manuel canlı hesap</h2>
    ${up.length ? `<label class="note">Maç <select id="lv-m">${up.map(f => `<option value="${esc(f.comp + "~" + f.id)}" ${f.comp + "~" + f.id === S.liveSel ? "selected" : ""}>${esc(f.home)} – ${esc(f.away)} (${esc(f.comp_name)}, ${fdate(f.date)})</option>`).join("")}</select></label>
    <div class="live"><label>Dakika: <b id="lv-tv">0</b><input type="range" id="lv-t" min="0" max="90" step="1" value="0"></label>${stepper("lv-h", "Ev skoru", 0)}${stepper("lv-a", "Dep. skoru", 0)}</div>
    <div class="live" id="lv-ht-row">${stepper("lv-hh", "Devre: ev", 0)}${stepper("lv-ha", "Devre: dep", 0)}<span class="note">İkinci yarıda devre skoru modele girer.</span></div>
    <div id="lv-out"></div>` : `<div class="empty">Hesaplanacak yaklaşan maç yok.</div>`}
   </section>
   <section class="card"><h2>Tarihsel yeniden oynatma</h2>
    <label class="note">Lig <select id="rp-lg">${leagues.map(l => `<option value="${esc(l.id)}" ${l.id === S.repLg ? "selected" : ""}>${esc(l.country)} · ${esc(l.name)}</option>`).join("")}</select></label>
    <div id="rp-box"></div></section></div>`;
  if (up.length) wireManual(up);
  $("#rp-lg").onchange = () => { S.repLg = $("#rp-lg").value; S.repSel = null; wireReplayLeague(); };
  wireReplayLeague();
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
function wireManual(up) {
  const get = id => +$("#" + id).textContent;
  const upd = async () => {
    S.liveSel = $("#lv-m").value;
    const lf = up.find(f => `${f.comp}~${f.id}` === S.liveSel);
    const C = await comp(fileOf(lf.kind, lf.comp)); const f = C && C.fixtures.find(x => x.id === lf.id);
    if (!f || !f.markets) { $("#lv-out").innerHTML = `<div class="empty">Maç verisi yüklenemedi.</div>`; return; }
    const t = +$("#lv-t").value; $("#lv-tv").textContent = t;
    const cur = [get("lv-h"), get("lv-a")];
    const inH2 = t >= 45; $("#lv-ht-row").classList.toggle("hide", !inH2);
    let ht = null;
    if (inH2) { const hh = Math.min(get("lv-hh"), cur[0]), ha = Math.min(get("lv-ha"), cur[1]); $("#lv-hh").textContent = hh; $("#lv-ha").textContent = ha; ht = [hh, ha]; }
    const r = FOAM.live({ lh: f.lh, la: f.la, half: C.half, rho: C.rho || 0, stop: C.stop }, t, cur, ht);
    $("#lv-out").innerHTML = liveBlock(r, f.home, f.away, t, cur);
  };
  $("#v-canli").querySelectorAll("[data-s]").forEach(b => b.onclick = () => {
    const o = $("#" + b.dataset.s); o.textContent = Math.max(0, Math.min(15, +o.textContent + +b.dataset.d));
    if ((b.dataset.s === "lv-h" || b.dataset.s === "lv-a") && $("#lv-t").value < 45) { $("#lv-hh").textContent = $("#lv-h").textContent; $("#lv-ha").textContent = $("#lv-a").textContent; }
    upd();
  });
  $("#lv-t").oninput = upd; $("#lv-m").onchange = upd;
  upd();
}
function scoreAt(r, t) { const c = [0, 0]; for (const g of r.goals) if (Math.min(90, g.min) <= t) c[g.team === "H" ? 0 : 1]++; return c; }
let rpObs = null;
async function wireReplayLeague() {
  const L = await comp(`league_${S.repLg}`);
  const rep = (L && L.replay) || [];
  if (!rep.length) { $("#rp-box").innerHTML = `<div class="empty">Bu ligde gol dakikası kayıtlı sınav maçı yok; yeniden oynatma yapılamıyor.</div>`; return; }
  if (!S.repSel || !rep.find(r => r.id === S.repSel)) S.repSel = rep[rep.length - 1].id;
  $("#rp-box").innerHTML = `<label class="note">Geçmiş maç <select id="rp-m">${rep.map(r => `<option value="${esc(r.id)}" ${r.id === S.repSel ? "selected" : ""}>${esc(r.home)} ${r.hg}-${r.ag} ${esc(r.away)} (${fdate(r.date)})</option>`).join("")}</select></label>
     <label class="note" style="display:block;margin-top:10px">Dakika: <b id="rp-tv">0</b><input type="range" id="rp-t" min="0" max="90" value="0" style="width:100%"></label>
     <div class="legend"><span><i style="background:var(--h)"></i>Ev kazanır</span><span><i style="background:var(--d)"></i>Beraberlik</span><span><i style="background:var(--a)"></i>Dep. kazanır</span><span>Dikey çizgi = gol</span></div>
     <div class="fig" id="rp-fig"><svg id="rp-svg" role="img" aria-label="Dakikaya göre maç sonucu olasılıkları"></svg></div>
     <div id="rp-out"></div>
     <p class="note">Maç önü gol beklentileri, o maçın haftasından önceki verilerle eğitilmiş modelden gelir (kronolojik sınav kaydı). Bu mod gerçek canlı akış değildir.</p>`;
  // her geçmiş maç, o haftanın modelinin yarı parametreleri ve ρ'su ile oynatılır; 90' = maç bitti (uzatmalar dahil)
  const series = r => Array.from({ length: 91 }, (_, t) => FOAM.live({ lh: r.lh, la: r.la, half: r.half || L.half, rho: r.rho || 0, stop: L.stop }, t === 90 ? 999 : t, scoreAt(r, t), t >= 45 ? [r.hthg, r.htag] : null));
  let r = rep.find(x => x.id === S.repSel), ser = series(r);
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
    $("#rp-out").innerHTML = liveBlock(ser[t], r.home, r.away, t, scoreAt(r, t)) + `<p class="note">Gerçekleşen sonuç: ${esc(r.home)} ${r.hg}-${r.ag} ${esc(r.away)} (devre ${r.hthg}-${r.htag}).</p>`;
    draw();
  };
  $("#rp-m").onchange = () => { S.repSel = $("#rp-m").value; r = rep.find(x => x.id === S.repSel); ser = series(r); upd(); };
  $("#rp-t").oninput = upd;
  if (rpObs) rpObs.disconnect(); rpObs = new ResizeObserver(draw); rpObs.observe(svg);
  upd();
}

/* ---------------- doğrulama ---------------- */
const NAMES = { model: "Seçilen model", poisson_only: "Yalnız Poisson güçleri", elo: "Elo (sıralı lojit)", climatology: "Frekans (bilgisiz)" };
function compSelect(id, list, cur) {
  return `<label class="note">Yarışma <select id="${id}">${list.map(c => `<option value="${esc(c.id)}" ${c.id === cur ? "selected" : ""}>${esc(c.country)} · ${esc(c.name)}${c.status === "ok" ? "" : " (yayında değil)"}</option>`).join("")}</select></label>`;
}
async function renderEvalTab() {
  const list = S.idx.competitions.filter(c => c.status !== "outage" && c.status !== "no_data" && (c.kind !== "cup" || c.id === "ucl"));
  const items = [{ id: "ozet", name: "Bütün yarışmalar — tahmin türlerine göre başarı", country: "Özet", status: "ok" }]
    .concat(list.map(c => c.kind === "cup" ? { ...c, id: "cups", name: "Kupalar (Avrupa ve yerel, ortak model)", country: "Kulüp" } : c));
  S.evSel = S.evSel || "ozet";
  const it = items.find(c => c.id === S.evSel) || items[0];
  if (!it) { $("#v-dogrulama").innerHTML = `<div class="empty">Sınav raporu yok.</div>`; return; }
  $("#v-dogrulama").innerHTML = compSelect("ev-c", items, it.id) + `<div id="ev-box"><div class="empty">Yükleniyor…</div></div>`;
  $("#ev-c").onchange = () => { location.hash = "dogrulama-" + $("#ev-c").value; };
  if (it.id === "ozet") renderEvalOverview();
  else if (it.kind === "league") {
    const [L, ev] = await Promise.all([comp(`league_${it.id}`), evalf(`eval_${it.id}`)]);
    renderEvalLeague(L, ev);
  } else {
    const ev = await evalf(it.id === "cups" ? "eval_cups" : `eval_${it.id}`);
    const C = await comp(it.id === "cups" ? "cups" : it.id);
    renderEvalSimple(it, ev, C);
  }
}
function scoreRow(name, s) {
  if (!s || !s.n) return "";
  return `<tr><td>${name}</td><td>${s.n}</td><td>${num(s["1x2_logloss"], 4)}</td><td>${num(s["1x2_rps"], 4)}</td><td>${pct(s["1x2_accuracy"])}</td><td>${num(s["ou25_logloss"], 4)}</td><td>${num(s["btts_logloss"], 4)}</td><td>${s.score_logloss ? num(s.score_logloss, 3) : "—"}</td><td>${s.ht1x2_logloss ? num(s.ht1x2_logloss, 4) : "—"}</td></tr>`;
}
const SCOREHEAD = `<thead><tr><th>Model</th><th>n</th><th>1X2 log loss</th><th>RPS</th><th>İsabet</th><th>2,5 Ü/A LL</th><th>KG LL</th><th>Skor LL</th><th>İY LL</th></tr></thead>`;
const CUPNAME = { ucl: "Şampiyonlar Ligi", uel: "Avrupa Ligi", uecl: "Konferans Ligi" };
const ci = c => c ? ` <span class="note">(${pct(c[0])}–${pct(c[1])})</span>` : "";
function cardTable(sc, title) {
  if (!sc || !sc.categories || !Object.keys(sc.categories).length) return "";
  const rows = Object.values(sc.categories);
  return `<h3>${title}</h3>
   <p class="note">"Doğru": modelin en olası gördüğü seçenek gerçekleşti. Başarı yanındaki aralık haftalık blok bootstrap %90 güven aralığıdır.
   Log loss düşük = iyi; parantez içi aynı türde lig frekansı (bilgisiz tahmin). ECE: verilen olasılık ile gerçekleşme oranı arasındaki ortalama fark (olasılık güvenilirliği; 0'a yakın = güvenilir).</p>
   <div class="scroll"><table class="m stack"><thead><tr><th>Tahmin türü</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Ort. olasılık</th><th>Log loss (frekans)</th><th>ECE</th></tr></thead><tbody>
   ${rows.map(r => `<tr><td>${esc(r.name)}</td><td>${r.n}</td><td>${r.correct}</td><td>${r.wrong}</td><td>${pct(r.accuracy)}${ci(r.accuracy_ci90)}</td><td>${pct(r.avg_conf)}</td>
     <td>${num(r.logloss, 3)}${r.base_logloss != null ? ` (${num(r.base_logloss, 3)})${r.beats_base === false ? ` <span class="badge warn">frekanstan iyi değil</span>` : ""}` : ""}</td><td>${pct(r.ece)}</td></tr>`).join("")}</tbody></table></div>
   ${bandsHtml(sc.categories["1x2"])}`;
}
function evTable(sm, title) {
  if (!sm || !sm.categories || !Object.keys(sm.categories).length) return "";
  const rows = Object.values(sm.categories);
  return `<h3>${title}</h3>
   <p class="note">Her maç yalnızca o ayın başından önceki maçlarla kurulan modelle tahmin edildi. Sızıntı kontrolü: ${sm.leakage_check && sm.leakage_check.max_train_date_lt_match_date !== false ? "geçti" : "BAŞARISIZ"}. Sınavı geçmeyen türlerde maç ekranında yarışma ortalaması gösterilir. Veri: 11footy (CC BY-NC 4.0)${sm.source && sm.source.last_match ? `, ${fdate(sm.source.last_match)} tarihine kadar` : ""}.</p>
   <div class="scroll"><table class="m stack"><thead><tr><th>Tahmin türü</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Log loss (frekans)</th><th>ECE</th><th>Sonuç</th></tr></thead><tbody>
   ${rows.map(r => `<tr><td>${esc(r.name)}</td><td>${r.n}</td><td>${r.correct}</td><td>${r.wrong}</td><td>${pct(r.accuracy)}</td><td>${num(r.logloss, 3)} (${num(r.base_logloss, 3)})</td><td>${pct(r.ece)}</td>
     <td>${r.pass === undefined ? "" : r.pass ? `<span class="badge ok">model</span>` : `<span class="badge">ortalama</span>`}</td></tr>`).join("")}</tbody></table></div>`;
}
function bandsHtml(r) {
  if (!r || !r.bands) return "";
  return `<p class="note">Maç sonucunda güven bandına göre: ${r.bands.map(b => `${esc(b.band)} → ${b.n} maç, beklenen ${pct(b.pred)}, gerçekleşen ${pct(b.obs)}`).join(" · ")}</p>`;
}
function prospHtml(pr) {
  if (!pr) return "";
  const cats = Object.values(pr.categories || {});
  return `<h3>Sonuçtan önce kaydedilen tahminler (ileriye dönük)</h3>
   <p class="note">Her maç için başlama saatinden önce kaydedilen son tahmin, gerçekleşen sonuçla karşılaştırılır. Bu, geçmişe dönük sınavdan bağımsız, en temiz başarı ölçüsüdür.</p>
   ${cats.length ? `<div class="scroll"><table class="m stack"><thead><tr><th>Tahmin türü</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Log loss</th></tr></thead><tbody>
    ${cats.map(c => `<tr><td>${esc(c.name)}</td><td>${c.n}</td><td>${c.correct}</td><td>${c.wrong}</td><td>${pct(c.accuracy)}</td><td>${num(c.logloss, 3)}</td></tr>`).join("")}</tbody></table></div>`
    : `<p>Henüz sonuçlanmış kayıtlı tahmin yok. ${pr.matches_with_prediction || 0} maç için başlama saatinden önce tahmin kaydedildi (${pr.logged || 0} kayıt).</p>`}`;
}
function prospAll(pr) {
  if (!pr) return "";
  const rows = [...Object.values(pr.categories || {}), ...Object.values((pr.events || {}).categories || {})];
  return `<h3>Gerçek başarı: maçtan önce kaydedilen tahminler</h3>
   <p class="note">Tahmin maç başlamadan önce kayda yazılır, sonuç gelince karşılaştırılır; sonradan değiştirilemez. ${pr.matches_with_prediction || 0} maç için tahmin kaydedildi, ${pr.resolved || 0} maç sonuçlandı${pr.first_logged_at ? ` (ilk kayıt ${esc(pr.first_logged_at.slice(0, 10))})` : ""}. Korner ve kart sonuçları kaynak güncellendikçe (birkaç haftada bir) eklenir.</p>
   ${rows.length ? `<div class="scroll"><table class="m stack"><thead><tr><th>Tahmin türü</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Log loss</th></tr></thead><tbody>
    ${rows.map(c => `<tr><td>${esc(c.name)}</td><td>${c.n}</td><td>${c.correct}</td><td>${c.wrong}</td><td>${c.accuracy ? pct(c.accuracy) : "%0"}</td><td>${num(c.logloss, 3)}</td></tr>`).join("")}</tbody></table></div>` : `<p>Henüz sonuçlanmış kayıtlı tahmin yok.</p>`}`;
}
let OV_CAT = "1x2";
function renderEvalOverview() {
  const sc = S.idx.scorecard || {}, all = sc.all || {}, per = sc.leagues || {};
  if (!Object.keys(all).length) { $("#ev-box").innerHTML = `<div class="empty">Kategori karnesi henüz üretilmedi (haftalık sınav çalışınca dolar).</div>`; return; }
  const cats = Object.entries(all);
  if (!all[OV_CAT]) OV_CAT = cats[0][0];
  const lg = Object.entries(per).filter(([, v]) => v.categories[OV_CAT]).sort((a, b) => b[1].categories[OV_CAT].accuracy - a[1].categories[OV_CAT].accuracy);
  $("#ev-box").innerHTML = `<h2>Tahmin türlerine göre başarı (bütün yarışmalar, son sınav dönemi)</h2>
   <p class="note">Geçmiş maçlarda, her maç yalnızca o tarihten önceki verilerle tahmin edildi (kronolojik sınav). "Doğru" = modelin en olası gördüğü seçenek gerçekleşti.
   Başarı yüzdesi tek başına yanıltıcı olabilir: olasılığın güvenilirliği için log loss (frekansla kıyas) ve ECE sütunlarına bakın.</p>
   <div class="scroll"><table class="m stack"><thead><tr><th>Tahmin türü</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Log loss (frekans)</th><th>ECE</th></tr></thead><tbody>
   ${cats.map(([k, r]) => `<tr><td>${esc(r.name)}</td><td>${r.n}</td><td>${r.correct}</td><td>${r.wrong}</td><td>${pct(r.accuracy)}</td><td>${num(r.logloss, 3)}${r.base_logloss != null ? ` (${num(r.base_logloss, 3)})` : ""}</td><td>${pct(r.ece)}</td></tr>`).join("")}</tbody></table></div>
   ${prospAll(S.idx.prospective)}
   ${S.idx.events_scorecard ? evTable({ categories: S.idx.events_scorecard.all, leakage_check: { max_train_date_lt_match_date: S.idx.events_scorecard.leakage_ok } }, "Korner, kart, penaltı, duran top (5 büyük lig ve UEFA kupaları, son sınav)") : ""}
   <h3>Yarışmalara göre</h3>
   <label class="note">Tahmin türü <select id="ov-cat">${cats.map(([k, r]) => `<option value="${k}" ${k === OV_CAT ? "selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>
   <div class="scroll"><table class="m stack"><thead><tr><th>Yarışma</th><th>Maç</th><th>Doğru</th><th>Yanlış</th><th>Başarı</th><th>Log loss (frekans)</th><th>ECE</th></tr></thead><tbody>
   ${lg.map(([id, v]) => { const r = v.categories[OV_CAT]; return `<tr><td><a href="#dogrulama-${esc(id)}">${esc(v.name)}</a></td><td>${r.n}</td><td>${r.correct}</td><td>${r.wrong}</td><td>${pct(r.accuracy)}</td><td>${num(r.logloss, 3)}${r.base_logloss != null ? ` (${num(r.base_logloss, 3)})` : ""}</td><td>${pct(r.ece)}</td></tr>`; }).join("")}</tbody></table></div>`;
  $("#ov-cat").onchange = () => { OV_CAT = $("#ov-cat").value; renderEvalOverview(); };
}
function renderEvalSimple(it, ev, C) {
  if (!ev) { $("#ev-box").innerHTML = `<div class="empty">Sınav raporu yüklenemedi.</div>`; return; }
  const t = ev.periods.test, c = ev.periods.calib;
  const tbl = d => `<div class="scroll"><table class="m stack">${SCOREHEAD}<tbody>${scoreRow("Model", d.model)}${scoreRow("Frekans (bilgisiz)", d.climatology)}
    ${d.competitive_only ? scoreRow("Model — yalnız resmî maçlar", d.competitive_only) + scoreRow("Model — yalnız hazırlık maçları", d.friendly_only) : ""}
    ${d.by_comp ? Object.entries(d.by_comp).map(([k, v]) => scoreRow("Model — " + esc(CUPNAME[k] || (S.idx.competitions.find(x => x.id === k) || {}).name || k), v)).join("") : ""}</tbody></table></div>`;
  const pen = t.penalty_goal;
  $("#ev-box").innerHTML = `<h2>${esc(it.name)}: kronolojik sınav</h2>
   <p class="note">Her maç, o maçın tarihinden önceki sonuçlarla hesaplanan güç puanları ve ay başında yalnızca önceki maçlarla kurulan gol modeliyle tahmin edildi. Yalnızca iki takımın da son dönemde yeterli maçı olan karşılaşmalar sınava girer. Sızıntı kontrolü: ${t.leakage_check && t.leakage_check.max_train_date_lt_match_date ? "geçti" : "BAŞARISIZ"}.</p>
   <div class="kpis"><div class="kpi"><div class="n">${t.model.n}</div><div class="l">son sınav maç sayısı</div></div>
    <div class="kpi"><div class="n">${num(t.model["1x2_logloss"], 3)}</div><div class="l">model 1X2 log loss (frekans ${num((t.climatology || {})["1x2_logloss"], 3)})</div></div>
    <div class="kpi"><div class="n">${pct(t.model["1x2_accuracy"])}</div><div class="l">en olası sonucun tutma oranı</div></div>
    <div class="kpi"><div class="n">${C && C.gate.ok ? "Yayında" : "Kapalı"}</div><div class="l">${esc(C ? C.gate.rule : "")}</div></div></div>
   <h3>Son sınav (${esc(t.range.join(" → "))})</h3>${tbl(t)}
   <h3>Kalibrasyon dönemi (${esc(c.range.join(" → "))})</h3>${tbl(c)}
   ${pen ? `<h3>Penaltı golü olasılığı</h3><p>${pen.n} maçta log loss: model ${num(pen.model_logloss, 4)}, sabit oran ${num(pen.constant_logloss, 4)} (${pen.model_logloss < pen.constant_logloss ? "model daha iyi" : "model sabit orandan iyi değil"}).</p>` : ""}
   <h3>Kalibrasyon eğrisi (son sınav)</h3><div class="fig" style="max-width:560px"><svg id="cal" role="img" aria-label="Tahmin edilen ve gerçekleşen oranlar"></svg></div>
   ${C && C.leagues_rating ? `<h3>Liglerin göreli gücü (ligler arası maçlardan)</h3><div class="scroll"><table class="m"><tbody>${Object.entries(C.leagues_rating).map(([k, v]) => { const x = S.idx.competitions.find(c => c.id === k) || {}; return `<tr><td>${esc(x.country || "")} · ${esc(x.name || k)}</td><td>${v > 0 ? "+" : ""}${num(v, 0)}</td></tr>`; }).join("")}</tbody></table></div><p class="note">Ligler yalnızca Avrupa kupaları ve kupa maçlarıyla birbirine bağlanır; az maçla bağlanan liglerin puanı daha belirsizdir.</p>` : ""}
   ${cardTable(t.scorecard, `Tahmin türlerine göre başarı (son sınav, ${t.scorecard ? t.scorecard.n : 0} maç)`)}
   ${C && C.events_eval ? Object.entries(C.events_eval).map(([k, v]) => evTable(v, `${esc(CUPNAME[k] || k)}: korner, kart, penaltı, duran top`)).join("") : ""}
   ${C ? prospHtml(C.prospective) : ""}`;
  if (t.calibration && t.calibration.H) drawCal(t.calibration);
}
function renderEvalLeague(L, ev) {
  if (!ev || !L) { $("#ev-box").innerHTML = `<div class="empty">Sınav raporu yüklenemedi.</div>`; return; }
  const t = ev.periods.test, c = ev.periods.calib;
  const tbl = d => `<div class="scroll"><table class="m stack">${SCOREHEAD}<tbody>${Object.keys(NAMES).map(k => scoreRow(NAMES[k], d[k])).join("")}</tbody></table></div>`;
  const lv = ev.live.test, lc = ev.live_minutes_test_cur_season;
  const lvRows = Object.entries(lv).concat(Object.entries(lc).filter(([m]) => !["0", "45"].includes(m)).map(([m, v]) => [m + "*", v])).filter(([, v]) => v.model.n)
    .map(([m, v]) => `<tr><td>${m}'</td><td>${v.model.n}</td><td>${num(v.model.logloss, 3)}</td><td>${num(v.prematch.logloss, 3)}</td><td>${num(v.naive.logloss, 3)}</td></tr>`).join("");
  const pr = L.prospective, sel = ev.selection, hy = L.hyper, q = ev.data_quality.seasons;
  const g = L.gate;
  $("#ev-box").innerHTML = `
   <h2>${esc(L.country)} ${esc(L.name)}: model gerçek tahmin koşullarında nasıl çalıştı?</h2>
   ${!g.ok || !g.fresh_ok ? `<div class="alert">${!g.ok ? `Bu lig yayın kapısını geçemedi (${esc(g.rule)}). ` : ""}${!g.fresh_ok ? `Veri tazeliği kapısı: ${esc(g.fresh_rule)} koşulu sağlanmıyor. ` : ""}Tahminleri yayımlanmıyor.</div>` : ""}
   <p class="note">Her tahmin yalnızca o haftadan önceki verilerle eğitilen modelle yapıldı. Ayarlar ${esc(sel.periods.select.join(" → "))} döneminde seçildi; kalibrasyon ${esc(c.range.join(" → "))}, son sınav ${esc(t.range.join(" → "))} dönemindedir. Log loss ve RPS ne kadar düşükse o kadar iyi.</p>
   <div class="kpis">
    <div class="kpi"><div class="n">${t.model.n}</div><div class="l">son sınav maç sayısı</div></div>
    <div class="kpi"><div class="n">${num(t.model["1x2_logloss"], 3)}</div><div class="l">model 1X2 log loss (Elo ${num(t.elo["1x2_logloss"], 3)}, frekans ${num(t.climatology["1x2_logloss"], 3)})</div></div>
    <div class="kpi"><div class="n">${pct(t.model["1x2_accuracy"])}</div><div class="l">en olası sonucun tutma oranı</div></div>
    <div class="kpi"><div class="n">${pr.resolved || 0}</div><div class="l">sonuçtan önce kaydedilip sonuçlanan tahmin (${pr.logged || 0} kayıt)</div></div></div>
   <h3>Son sınav (${esc(t.range.join(" → "))})</h3>${tbl(t)}
   <p class="note">Tarihi yaklaşık maç oranı: ${pct(t.date_approx_share)}. Sızıntı kontrolü: ${t.leakage_check.max_train_date_lt_block_start ? "geçti" : "BAŞARISIZ"} (${t.leakage_check.n} tahmin).</p>
   ${ev.sensitivity ? `<p class="note">${esc(ev.availability_rule || "")} Duyarlılık: ${esc(ev.sensitivity.rule)} varsayımıyla 1X2 log loss ${num(ev.sensitivity.model["1x2_logloss"], 4)} (ana sınav ${num(t.model["1x2_logloss"], 4)}).</p>` : ""}
   ${cardTable(t.scorecard, "Tahmin türlerine göre başarı (son sınav)")}
   ${evTable(L.events_eval, "Korner, kart, penaltı, duran top (son sınav)")}
   <h3>Kalibrasyon dönemi (${esc(c.range.join(" → "))})</h3>${tbl(c)}
   <h3>Kalibrasyon eğrisi (son sınav)</h3>
   <div class="legend"><span><i style="background:var(--h)"></i>Ev kazanır</span><span><i style="background:var(--d)"></i>Beraberlik</span><span><i style="background:var(--a)"></i>Dep. kazanır</span><span>Köşegen = mükemmel kalibrasyon</span></div>
   <div class="fig" style="max-width:560px"><svg id="cal" role="img" aria-label="Tahmin edilen ve gerçekleşen oranlar"></svg></div>
   <p class="note">ECE: ${Object.entries(t.calibration).map(([k, v]) => `${k === "OU2.5" ? "2,5 Ü/A" : (k === "BTTS" ? "KG" : k)} ${num(v.ece, 3)}`).join(" · ")}. 1X2 sıcaklık ölçeklemesi (T=${num(ev.temperature.T, 2)}) uygulanmadı: ${esc(ev.temperature.reason)}</p>
   <h3>Canlı model sınavı (tarihsel yeniden oynatma)</h3>
   <div class="scroll"><table class="m"><thead><tr><th>Dakika</th><th>n</th><th>Canlı model</th><th>Maç önü tahmin</th><th>Skora koşullu frekans</th></tr></thead><tbody>${lvRows}</tbody></table></div>
   ${prospHtml(pr)}
   <h3>Öğrenme: şampiyon / rakip</h3>
   <p class="note">Model her hafta en son sonuçlarla yeniden eğitilir. Haftalık sınavda, seçim tablosundaki farklı ağırlıklı en iyi aday (rakip) kalibrasyon döneminde aynı maçlarda şampiyonla karşılaştırılır; rakip ancak anlamlı biçimde daha iyiyse (blok bootstrap %90 üst sınırı &lt; 0) şampiyon olur.</p>
   <p>${ev.challenger && ev.challenger.challenger ? `Son kontrol: rakip <code>${esc(ev.challenger.challenger)}</code>, ${ev.challenger.n} maçta ölçüt farkı ${num(ev.challenger.mean_diff, 4)} (üst sınır ${num(ev.challenger.ci90_hi, 4)}) → ${ev.challenger.promoted ? "<b>rakip şampiyon oldu</b>" : "şampiyon korundu"}.` : "Henüz rakip kontrolü yapılmadı."}
   ${(ev.history || []).length ? `<br>Geçmiş değişiklikler: ${ev.history.map(h => `${fdt(h.at)}: ${esc(h.from)} → ${esc(h.to)}`).join(" · ")}` : ""}</p>
   <h3>Seçilen model</h3>
   <table class="m"><tbody>
    <tr><td>Zaman sönümü ξ</td><td>${hy.xi} / gün (${hy.xi ? Math.round(Math.log(2) / hy.xi) + " gün yarı ömür" : "sönüm yok"})</td></tr>
    <tr><td>Elo→gol bileşeninin ağırlığı α</td><td>${hy.alpha}</td></tr>
    <tr><td>Ridge cezası</td><td>${hy.ridge}</td></tr>
    <tr><td>Dixon–Coles düşük skor düzeltmesi</td><td>${hy.dc ? "açık" : "kapalı"}</td></tr>
    <tr><td>Yarı yapısı</td><td>ilk yarı payı ev ${pct(L.half.phi_h)}, dep ${pct(L.half.phi_a)}</td></tr></tbody></table>
   <h3>Veri kalitesi</h3>
   ${qualityHtml(L.freshness && L.freshness.quality)}
   <div class="scroll"><table class="m stack"><thead><tr><th>Sezon</th><th>Fikstür</th><th>Oynanan</th><th>Devre skoru</th><th>Wikipedia'dan</th><th>Çapraz kontrol</th><th>Çözülmemiş</th></tr></thead><tbody>
    ${Object.entries(q).map(([s, v]) => `<tr><td>${s}</td><td>${v.fixtures}</td><td>${v.played_total}</td><td>${v.ht_available}</td><td>${v.filled_from_wikipedia || 0}</td><td>${v.crosscheck_agree != null ? `${v.crosscheck_agree} uyumlu / ${v.crosscheck_mismatch} uyumsuz` : "—"}</td><td>${v.unresolved_past_fixtures}</td></tr>`).join("")}</tbody></table></div>`;
  drawCal(t.calibration);
}
function qualityHtml(q) {
  if (!q) return "";
  const ol = q.openligadb;
  return `<ul class="note">${(q.issues || []).map(i => `<li>${esc(i)}</li>`).join("") || "<li>Otomatik denetimde sorun bulunmadı.</li>"}
   ${q.missing_result_share != null ? `<li>Güncel sezonda tarihi geçmiş fikstürlerde sonucu eksik oranı: ${pct(q.missing_result_share)}</li>` : ""}
   ${q.upcoming_time_known_share != null ? `<li>Yaklaşan maçlarda başlama saati bilinen oran: ${pct(q.upcoming_time_known_share)}</li>` : ""}
   ${ol ? `<li>OpenLigaDB (ODbL): ${ol.times_added} saat eklendi, ${ol.times_corrected} saat düzeltildi, ${ol.dates_updated} tarih güncellendi; sonuç çapraz kontrolü ${ol.crosscheck_agree} uyumlu / ${ol.crosscheck_mismatch} uyumsuz.</li>` : ""}</ul>`;
}
let calObs = null;
function drawCal(cal) {
  const svg = $("#cal"); if (!svg) return;
  const draw = () => {
    const W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
    const p = { l: 40, r: 12, t: 10, b: 32 }, X = v => p.l + (W - p.l - p.r) * v, Y = v => p.t + (H - p.t - p.b) * (1 - v);
    let s = [0, .2, .4, .6, .8, 1].map(v => `<line x1="${X(0)}" x2="${X(1)}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${p.l - 6}" y="${Y(v) + 4}" font-size="11" text-anchor="end" fill="var(--mute)">${v * 100}</text><text x="${X(v)}" y="${H - 14}" font-size="11" text-anchor="middle" fill="var(--mute)">${v * 100}</text>`).join("");
    s += `<line x1="${X(0)}" y1="${Y(0)}" x2="${X(1)}" y2="${Y(1)}" stroke="var(--mute)" stroke-dasharray="4 4"/>`;
    s += `<text x="${X(.5)}" y="${H - 1}" font-size="11" text-anchor="middle" fill="var(--mute)">Tahmin edilen (%)</text>`;
    for (const [k, c] of [["H", "var(--h)"], ["D", "var(--d)"], ["A", "var(--a)"]]) {
      const b = (cal[k] || {}).bins || [];
      s += `<path d="${b.map((r, i) => `${i ? "L" : "M"}${X(r.pred)},${Y(r.obs)}`).join("")}" fill="none" stroke="${c}" stroke-width="1.5"/>`;
      s += b.map(r => `<circle cx="${X(r.pred)}" cy="${Y(r.obs)}" r="${2 + Math.sqrt(r.n) / 2}" fill="${c}" fill-opacity=".8"><title>${k}: tahmin ${pct(r.pred)}, gerçekleşen ${pct(r.obs)}, n=${r.n}</title></circle>`).join("");
    }
    svg.innerHTML = s;
  };
  if (calObs) calObs.disconnect(); calObs = new ResizeObserver(draw); calObs.observe(svg);
}

/* ---------------- puan durumu ---------------- */
async function renderTableTab() {
  const list = S.idx.competitions.filter(c => c.kind === "league" && c.status !== "outage");
  S.ptSel = S.ptSel || "tr1";
  const it = list.find(c => c.id === S.ptSel) || list[0];
  if (!it) { $("#v-puan").innerHTML = `<div class="empty">Lig yok.</div>`; return; }
  const L = await comp(`league_${it.id}`);
  const st = (L && L.standings) || [];
  $("#v-puan").innerHTML = compSelect("pt-c", list, it.id) + `<h2>${esc(it.country)} ${esc(it.name)} puan durumu</h2>
   <p class="note">Kaynak verisinden hesaplanmıştır (son sonuç ${L && L.freshness.last_result_date ? fdate(L.freshness.last_result_date) : "—"}). Hükmen sonuçlar ve puan silme cezaları yansımamış olabilir; resmî tablo değildir.</p>
   <div class="scroll"><table class="m"><thead><tr><th>#</th><th>Takım</th><th>O</th><th>G</th><th>B</th><th>M</th><th>A</th><th>Y</th><th>Av</th><th>P</th><th>Son 5</th></tr></thead><tbody>
   ${st.map((r, i) => `<tr><td>${i + 1}</td><td style="text-align:left">${esc(r.team)}</td><td>${r.p}</td><td>${r.w}</td><td>${r.d}</td><td>${r.l}</td><td>${r.gf}</td><td>${r.ga}</td><td>${r.gf - r.ga}</td><td><b>${r.pts}</b></td><td>${esc(r.form)}</td></tr>`).join("")}</tbody></table></div>`;
  $("#pt-c").onchange = () => { location.hash = "puan-" + $("#pt-c").value; };
}

/* ---------------- kapsam ---------------- */
const WHY = {
  stale: c => `Kaynakta güncel sonuç yok (son sonuç ${c.last_result_date ? fdate(c.last_result_date) : "hiç"}${c.stale_days != null ? `, ${c.stale_days} gün önce` : ""}). Eski veriyle tahmin yayımlanmaz.`,
  gate_failed: c => `Kronolojik sınavda frekans modelini geçemedi${c.test_logloss != null ? ` (log loss ${num(c.test_logloss, 3)} ≥ ${num(c.clim_logloss, 3)}, n=${c.test_n})` : ""}.`,
  outage: c => `Kaynağa ulaşılamadı: ${c.reason || ""}`,
  no_data: () => "Kaynakta bu sezon için maç bulunamadı.",
};
function renderCoverage() {
  const cs = S.idx.competitions;
  const on = cs.filter(c => c.status === "ok"), off = cs.filter(c => c.status !== "ok");
  const audit = cs.map(c => {
    const notes = [];
    if (c.status === "outage") notes.push(c.cached ? `Kaynak kesintisi; son sağlıklı veri (${fdt(c.last_ok_at)}) korunuyor` : "Kaynak kesintisi: " + (c.reason || ""));
    if (c.status === "stale") notes.push(`Son sonuç ${c.stale_days} gün önce: veri eskimiş`);
    if (c.cached && c.status !== "outage") notes.push(`Bu derlemede kaynak alınamadı; ${fdt(c.last_ok_at)} tarihli son sağlıklı tahminler gösteriliyor`);
    if (c.missing_result_share > 0) notes.push(`Geçmiş fikstürlerde sonuç eksik: ${pct(c.missing_result_share)}`);
    (c.quality_issues || []).forEach(i => notes.push(i));
    (c.errors || []).forEach(i => notes.push(i));
    return [c, notes];
  }).filter(([, n]) => n.length);
  $("#v-kapsam").innerHTML = `<h2>Otomatik veri denetimi</h2>
   <p class="note">Her derlemede eksik, hatalı ve eski veri otomatik aranır: kaynak kesintisi, eskimiş sonuçlar, eksik sonuçlar, yinelenen maçlar, maç sonunu aşan devre skorları, iki kaynak arasında uyuşmayan sonuçlar ve hatalı başlama saatleri. Sorunlu veri tahmine girmez.</p>
   ${audit.length ? `<div class="scroll"><table class="m stack"><thead><tr><th>Yarışma</th><th>Bulgu</th></tr></thead><tbody>
    ${audit.map(([c, n]) => `<tr><td>${esc(c.country)} · ${esc(c.name)}</td><td>${n.map(esc).join("<br>")}</td></tr>`).join("")}</tbody></table></div>` : `<p>Bu derlemede sorun bulunmadı.</p>`}
   <h2>Kapsam</h2>
   <p>Kapsam: dünyanın en önemli 15 ligi (her ülkeden yalnızca en üst lig), bu ülkelerin kupaları, Avrupa ve diğer kıta kulüp turnuvaları, Dünya Kupası, Uluslar Ligi ve bütün millî maçlar. Bir yarışma ancak <b>ücretsiz ve otomatik kullanıma izin veren</b> bir kaynakta güncel fikstür ve sonuç varsa, ve model o yarışmada <b>kronolojik sınavı geçerse</b> yayımlanır. Aşağıda kapsananlar ve kapsanamayanlar gerekçesiyle listelenir.</p>
   <h3>Yayında (${on.length})</h3>
   <div class="scroll"><table class="m stack"><thead><tr><th>Yarışma</th><th>Tür</th><th>21 günde analizli maç</th><th>Son sonuç</th><th>Sınav (1X2 log loss / frekans)</th></tr></thead><tbody>
    ${on.map(c => `<tr><td>${esc(c.country)} · ${esc(c.name)}</td><td>${KIND[c.kind]}</td><td>${c.fixtures}${c.fixtures_insufficient ? ` (+${c.fixtures_insufficient} veri yetersiz)` : ""}</td><td>${c.last_result_date ? fdate(c.last_result_date) : "—"}</td><td>${c.test_logloss != null ? `${num(c.test_logloss, 3)} / ${num(c.clim_logloss, 3)}` : "ortak kupa modeli"}</td></tr>`).join("")}</tbody></table></div>
   <h3>Kayıtlı ama yayında değil (${off.length})</h3>
   <div class="scroll"><table class="m stack"><thead><tr><th>Yarışma</th><th>Gerekçe</th></tr></thead><tbody>
    ${off.map(c => `<tr><td>${esc(c.country)} · ${esc(c.name)}</td><td>${esc((WHY[c.status] || (() => c.status))(c))}</td></tr>`).join("")}</tbody></table></div>
   <h3>Hesaplanmayan olaylar</h3>
   <ul>
    <li><b>Korner, kart, penaltı, duran top:</b> yalnızca İngiltere, İspanya, İtalya, Almanya, Fransa ligleri ve Şampiyonlar/Avrupa/Konferans Ligi için hesaplanır (11footy). Diğer liglerde maç başına takım istatistiği içeren izinli ücretsiz kaynak yok. 11footy sürümleri birkaç haftada bir yayımlanır; son sürümden sonraki maçlar modele bir sonraki sürümle girer.</li>
    <li><b>Kulüp oyuncularının performansı:</b> güncel sezon için eksiksiz golcü/dakika verisi yok. Millî takımlar için golcü payları (CC0 veri) gösterilir.</li>
    <li><b>Penaltı:</b> yalnızca "penaltıdan gol" olasılığı hesaplanır; kaçan penaltılar ve penaltı kararı verisi yok.</li>
    <li><b>Kadro, sakatlık, ceza, haber, gerçek bahis oranı:</b> maç öncesi güncel ve otomatik kullanıma izin veren ücretsiz kaynak yok; modele girmez. Kupon oluşturucuda kendi gördüğünüz oranı elle girebilirsiniz.</li>
    <li><b>Gerçek canlı akış:</b> izinli ücretsiz kaynak yok; canlı hesap manuel giriş ve tarihsel yeniden oynatma ile çalışır.</li>
    <li><b>Kupalarda veri yetersiz maçlar:</b> takımlardan birinin son 365 günde kapsadığımız liglerde/kupalarda en az 10 maçı yoksa maç listelenir ama analiz yapılmaz.</li>
   </ul>
   <h2>Veri kaynakları ve koşulları</h2>
   <ul>
    <li><b>OpenFootball</b> (europe, england, deutschland, espana, italy, austria, belgium, champions-league, world, south-america depoları) — CC0 1.0 kamu malı: fikstür, sonuç, devre skoru, kısmen gol dakikası; Avrupa kupaları arşivi.</li>
    <li><b>Wikipedia (İngilizce)</b> sezon sayfalarındaki sonuç matrisleri ve maç kutuları — metin CC BY-SA 4.0, maç skorları olgusal veri. Güncel sezon sonuçlarını tamamlamak ve kupa fikstürleri için kullanılır; çakışan maçlar iki kaynakta karşılaştırılır.</li>
    <li><b>martj42/international_results</b> — CC0: 1872'den bugüne millî maç sonuçları, golcüler, gol dakikaları, penaltılar.</li>
    <li><b>martj42/womens-international-results</b> — Unlicense (kamu malı): kadın millî maç sonuçları ve golcüler.</li>
    <li><b>11footy</b> (github.com/fm-devlab/11footy-dataset) — CC BY-NC 4.0, ticari olmayan kullanım: maç başına korner, sarı/kırmızı kart, penaltı, duran top şutları ve xG. Ham veri yayımlanmaz; yalnızca türetilmiş olasılıklar.</li>
    <li><b>OpenLigaDB</b> (openligadb.de) — ODbL 1.0: Bundesliga ve 2. Bundesliga güncel sezon kesin başlama saatleri ve sonuç çapraz kontrolü. Bu saatler (fikstür verisindeki başlama saati alanı) ODbL 1.0 lisansı altındadır; kaynak: OpenLigaDB.</li>
   </ul>
   <p class="note"><b>Kullanılmayanlar:</b> football-data.co.uk (koşulları otomatik/bot kullanımını dışlıyor), Football Charts oran arşivi (ücretli), StatsBomb açık verisi (güncel sezon yok, lisans metni doğrulanamadı), API-Football ve benzeri anahtarlı servisler (hesap ve çoğu zaman ödeme gerektirir), canlı skor siteleri (izinli değil). Kullanıcı istekleri hiçbir kaynağa gitmez; site yalnızca günlük derleme çıktısını okur.</p>
   <p class="note">Olasılıklar istatistiksel tahmindir. Bu araç bahis tavsiyesi vermez ve para işlemi yapmaz.</p>`;
}

new MutationObserver(() => document.querySelectorAll("table.stack:not([data-lb])").forEach(t => {
  t.dataset.lb = 1; const hs = [...t.querySelectorAll("thead th")].map(th => th.textContent);
  t.querySelectorAll("tbody tr").forEach(tr => [...tr.children].forEach((td, i) => td.setAttribute("data-l", hs[i] || "")));
})).observe(document.querySelector("main"), { childList: true, subtree: true });
$("#tabs").onclick = e => { const b = e.target.closest("button"); if (b) location.hash = b.dataset.tab; };
addEventListener("hashchange", route);
boot();
}
