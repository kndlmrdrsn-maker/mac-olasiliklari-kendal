/* Oran Örüntüsü Analiz Motoru — ana olasılık motorundan bağımsız.
   Girdi: kullanıcının kendi bilgisayarındaki geçmiş maç + oran CSV dosyası (tarayıcıda işlenir, hiçbir yere gönderilmez).
   Yapılanlar:
     * Oranlardan marjı ayıklanmış piyasa olasılığı (orantılı normalleştirme) ve piyasa marjı
     * Açılış → kapanış oran hareketi
     * Örüntüler: favori oran bandı, oran hareketi, olasılık kombinasyonu, beraberlik oranı bandı, 2,5 Ü/A bandı
     * Her örüntü için gerçekleşme sıklığı, piyasanın beklediği olasılık, fark, Wilson %95 aralığı,
       varsayımsal 1 birimlik geçmiş getiri ve KRONOLOJİK GEÇERLİLİK: örüntü ilk %70'lik dönemde bulunur,
       son %30'luk dönemde sınanır; çoklu karşılaştırma için Benjamini–Hochberg (q = 0,10) uygulanır
     * Piyasa kalibrasyonu (oranların ima ettiği olasılık ile gerçekleşme)
     * Benzer oranlı geçmiş maçlar (en yakın komşu) ve sonuç dağılımı
   Veri veya tahmin uydurulmaz: eksik/bozuk satırlar sayılır ve dışarıda bırakılır. */
(function (root) {
  "use strict";

  // ---------------------------------------------------------------- CSV
  function parseCSV(text) {
    text = String(text || "").replace(/^﻿/, "");
    const first = text.split(/\r?\n/, 1)[0] || "";
    const delim = [",", ";", "\t"].map(d => [d, first.split(d).length]).sort((a, b) => b[1] - a[1])[0][0];
    const rows = []; let row = [], cell = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; }
        else cell += c;
      } else if (c === '"') q = true;
      else if (c === delim) { row.push(cell); cell = ""; }
      else if (c === "\n" || c === "\r") {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(cell); cell = "";
        if (row.some(x => x.trim() !== "")) rows.push(row);
        row = [];
      } else cell += c;
    }
    row.push(cell);
    if (row.some(x => x.trim() !== "")) rows.push(row);
    return rows;
  }

  // ---------------------------------------------------------------- sütun tanıma
  const CAND = {
    date: ["date", "tarih"],
    home: ["hometeam", "home", "ev", "ev sahibi", "home_team"],
    away: ["awayteam", "away", "deplasman", "away_team"],
    hg: ["fthg", "hg", "home_goals", "ev_gol", "ms_ev"],
    ag: ["ftag", "ag", "away_goals", "dep_gol", "ms_dep"],
    hthg: ["hthg", "iy_ev"], htag: ["htag", "iy_dep"],
    league: ["div", "league", "lig"],
    // açılış (football-data.co.uk: B365H vb. yayın anı oranları; Pinnacle PSH; ortalama AvgH)
    oH: ["acilis_1", "open_1", "b365h", "psh", "avgh", "whh", "iwh", "bwh"],
    oD: ["acilis_x", "open_x", "b365d", "psd", "avgd", "whd", "iwd", "bwd"],
    oA: ["acilis_2", "open_2", "b365a", "psa", "avga", "wha", "iwa", "bwa"],
    cH: ["kapanis_1", "close_1", "b365ch", "psch", "avgch", "whch", "iwch", "bwch"],
    cD: ["kapanis_x", "close_x", "b365cd", "pscd", "avgcd", "whcd", "iwcd", "bwcd"],
    cA: ["kapanis_2", "close_2", "b365ca", "psca", "avgca", "whca", "iwca", "bwca"],
    oO: ["acilis_ust25", "open_over25", "b365>2.5", "p>2.5", "avg>2.5"],
    oU: ["acilis_alt25", "open_under25", "b365<2.5", "p<2.5", "avg<2.5"],
    cO: ["kapanis_ust25", "close_over25", "b365c>2.5", "pc>2.5", "avgc>2.5"],
    cU: ["kapanis_alt25", "close_under25", "b365c<2.5", "pc<2.5", "avgc<2.5"],
  };
  const norm = s => String(s).trim().toLowerCase();

  function detectColumns(header) {
    const h = header.map(norm), map = {};
    for (const [k, list] of Object.entries(CAND)) {
      for (const name of list) { const i = h.indexOf(name); if (i >= 0) { map[k] = i; break; } }
    }
    // açılış ve kapanış aynı bahis şirketinden olmalı: kapanış B365CH ise açılış B365H
    const pair = (o, c) => {
      if (map[c] == null || map[o] == null) return;
      const cn = h[map[c]], on = h[map[o]];
      const want = { b365ch: "b365h", b365cd: "b365d", b365ca: "b365a", psch: "psh", pscd: "psd", psca: "psa",
        avgch: "avgh", avgcd: "avgd", avgca: "avga", whch: "whh", whcd: "whd", whca: "wha" }[cn];
      if (want && on !== want && h.includes(want)) map[o] = h.indexOf(want);
    };
    pair("oH", "cH"); pair("oD", "cD"); pair("oA", "cA");
    return map;
  }

  function parseDate(s) {
    s = String(s || "").trim();
    let m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (m) return `${m[1]}-${m[2]}-${m[3]}`;
    m = s.match(/^(\d{1,2})[./](\d{1,2})[./](\d{2,4})$/);
    if (m) {
      let y = +m[3]; if (y < 100) y += y < 70 ? 2000 : 1900;
      return `${y}-${String(m[2]).padStart(2, "0")}-${String(m[1]).padStart(2, "0")}`;
    }
    return null;
  }

  const num = s => { const v = parseFloat(String(s ?? "").replace(",", ".")); return Number.isFinite(v) ? v : null; };
  const int = s => { const v = num(s); return v != null && Number.isInteger(v) && v >= 0 && v < 40 ? v : null; };
  const okOdds = a => a.every(x => x != null && x >= 1.01 && x <= 1000);

  function triple(row, map, a, b, c) {
    if (map[a] == null || map[b] == null || map[c] == null) return null;
    const t = [num(row[map[a]]), num(row[map[b]]), num(row[map[c]])];
    return okOdds(t) ? t : null;
  }
  function pairOdds(row, map, a, b) {
    if (map[a] == null || map[b] == null) return null;
    const t = [num(row[map[a]]), num(row[map[b]])];
    return okOdds(t) ? t : null;
  }

  function implied(odds) {
    const inv = odds.map(o => 1 / o), s = inv.reduce((x, y) => x + y, 0);
    return { p: inv.map(x => x / s), margin: s - 1 };
  }

  function normalizeRows(table) {
    const [header, ...body] = table;
    const map = detectColumns(header || []);
    const rep = { read: body.length, used: 0, dropped: { tarih: 0, skor: 0, oran: 0 }, columns: {} };
    for (const k of Object.keys(CAND)) if (map[k] != null) rep.columns[k] = header[map[k]];
    const out = [];
    for (const r of body) {
      const date = map.date != null ? parseDate(r[map.date]) : null;
      if (!date) { rep.dropped.tarih++; continue; }
      const hg = map.hg != null ? int(r[map.hg]) : null, ag = map.ag != null ? int(r[map.ag]) : null;
      if (hg == null || ag == null) { rep.dropped.skor++; continue; }
      const open = triple(r, map, "oH", "oD", "oA"), close = triple(r, map, "cH", "cD", "cA");
      if (!open && !close) { rep.dropped.oran++; continue; }
      const hthg = map.hthg != null ? int(r[map.hthg]) : null, htag = map.htag != null ? int(r[map.htag]) : null;
      out.push({ date, home: map.home != null ? String(r[map.home]).trim() : "", away: map.away != null ? String(r[map.away]).trim() : "",
        league: map.league != null ? String(r[map.league]).trim() : "", hg, ag,
        ht: hthg != null && htag != null && hthg <= hg && htag <= ag ? [hthg, htag] : null,
        open, close, ouOpen: pairOdds(r, map, "oO", "oU"), ouClose: pairOdds(r, map, "cO", "cU") });
    }
    out.sort((a, b) => a.date.localeCompare(b.date));
    rep.used = out.length;
    rep.hasOpen = out.some(m => m.open); rep.hasClose = out.some(m => m.close);
    rep.hasOU = out.some(m => m.ouClose || m.ouOpen);
    rep.range = out.length ? [out[0].date, out[out.length - 1].date] : null;
    return { rows: out, report: rep };
  }

  // ---------------------------------------------------------------- olaylar ve örüntüler
  const res = m => (m.hg > m.ag ? 0 : m.hg === m.ag ? 1 : 2);
  // olay: [ad, gerçekleşti mi, piyasa olasılığı, piyasa oranı] — piyasa: kapanış varsa kapanış, yoksa açılış
  function events(m) {
    const ref = m.close || m.open, ip = implied(ref).p, r = res(m), ev = [
      ["1", r === 0, ip[0], ref[0]], ["X", r === 1, ip[1], ref[1]], ["2", r === 2, ip[2], ref[2]]];
    const ou = m.ouClose || m.ouOpen;
    if (ou) { const q = implied(ou).p; ev.push(["2,5 Üst", m.hg + m.ag > 2.5, q[0], ou[0]], ["2,5 Alt", m.hg + m.ag < 2.5, q[1], ou[1]]); }
    return ev;
  }

  function band(x, edges, fmt) {
    for (let i = 0; i < edges.length - 1; i++) if (x >= edges[i] && x < edges[i + 1]) return fmt(edges[i], edges[i + 1]);
    return null;
  }
  const f2 = x => x.toFixed(2).replace(".", ",");
  const pct = x => Math.round(x * 100);

  const GROUPS = {
    fav: { name: "Favori oran bandı (kapanış)", key: m => {
      const o = m.close || m.open; const fi = o[0] <= o[2] ? 0 : 2;
      const b = band(o[fi], [1.01, 1.3, 1.5, 1.75, 2.0, 2.3, 2.7, 1000], (a, z) => z >= 1000 ? `${f2(a)}+` : `${f2(a)}–${f2(z)}`);
      return b && `${fi === 0 ? "Ev" : "Deplasman"} favori · ${b}`;
    } },
    move: { name: "Açılış → kapanış oran hareketi", needs: "move", key: m => {
      if (!m.open || !m.close) return null;
      const d = implied(m.close).p[0] - implied(m.open).p[0];
      return d >= 0.05 ? "Ev lehine güçlü (≥5 puan)" : d >= 0.02 ? "Ev lehine (2–5 puan)" : d > -0.02 ? "Sabit (±2 puan)"
        : d > -0.05 ? "Deplasman lehine (2–5 puan)" : "Deplasman lehine güçlü (≥5 puan)";
    } },
    combo: { name: "Olasılık kombinasyonu (ev / deplasman, 10'ar puan)", key: m => {
      const p = implied(m.close || m.open).p, b = x => `%${Math.floor(x * 10) * 10}–${Math.floor(x * 10) * 10 + 10}`;
      return `Ev ${b(p[0])} · Dep ${b(p[2])}`;
    } },
    draw: { name: "Beraberlik oranı bandı (kapanış)", key: m => {
      const o = (m.close || m.open)[1];
      return band(o, [1.01, 3.0, 3.2, 3.4, 3.6, 4.0, 5.0, 1000], (a, z) => z >= 1000 ? `${f2(a)}+` : `${f2(a)}–${f2(z)}`);
    } },
    ou: { name: "2,5 Üst oranı bandı (kapanış)", needs: "ou", key: m => {
      const o = m.ouClose || m.ouOpen; if (!o) return null;
      return band(o[0], [1.01, 1.5, 1.7, 1.9, 2.1, 2.4, 1000], (a, z) => z >= 1000 ? `${f2(a)}+` : `${f2(a)}–${f2(z)}`);
    } },
  };

  function wilson(k, n, z = 1.96) {
    if (!n) return [0, 1];
    const p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
    return [Math.max(0, c - h), Math.min(1, c + h)];
  }
  // gerçekleşme sayısının piyasa olasılıklarına göre (Poisson-binom, normal yaklaşım) iki yönlü p değeri
  function pval(hits, probs) {
    const mu = probs.reduce((a, b) => a + b, 0), v = probs.reduce((a, p) => a + p * (1 - p), 0);
    if (v <= 0) return 1;
    const z = Math.abs(hits - mu) / Math.sqrt(v);
    return Math.min(1, 2 * (1 - phi(z)));
  }
  function phi(z) { // standart normal dağılım fonksiyonu
    const t = 1 / (1 + 0.2316419 * z), d = 0.3989423 * Math.exp(-z * z / 2);
    return 1 - d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  }

  function stats(list, evName) {
    let n = 0, k = 0, ps = [], ret = 0;
    for (const m of list) {
      const e = events(m).find(x => x[0] === evName); if (!e) continue;
      n++; if (e[1]) { k++; ret += e[3] - 1; } else ret -= 1;
      ps.push(e[2]);
    }
    const exp = n ? ps.reduce((a, b) => a + b, 0) / n : null;
    return { n, k, freq: n ? k / n : null, market: exp, ci: wilson(k, n), roi: n ? ret / n : null, p: n ? pval(k, ps) : 1 };
  }

  function analyzePatterns(rows, group, { split = 0.7, minDisc = 30, minVal = 15, q = 0.10 } = {}) {
    const G = GROUPS[group]; if (!G) throw new Error("Bilinmeyen örüntü grubu");
    const cut = Math.floor(rows.length * split), disc = rows.slice(0, cut), val = rows.slice(cut);
    const by = (list) => { const mp = new Map(); for (const m of list) { const k = G.key(m); if (k) (mp.get(k) || mp.set(k, []).get(k)).push(m); } return mp; };
    const all = by(rows), D = by(disc), V = by(val);
    const evNames = ["1", "X", "2", "2,5 Üst", "2,5 Alt"];
    const out = [];
    for (const [key, list] of all) {
      for (const ev of evNames) {
        const s = stats(list, ev); if (!s.n) continue;
        const d = stats(D.get(key) || [], ev), v = stats(V.get(key) || [], ev);
        out.push({ pattern: key, event: ev, ...s, disc: d, val: v, diff: s.freq - s.market });
      }
    }
    // Sınama: yeterli örneği olan bütün örüntü × sonuç satırları için doğrulama p değerleri üzerinden
    // Benjamini–Hochberg; bir satır ancak keşifte de sapmışsa (p < 0,10) ve iki dönemde sapma yönü aynıysa geçerlidir.
    const eligible = out.filter(r => r.disc.n >= minDisc && r.val.n >= minVal);
    const ranked = eligible.slice().sort((a, b) => a.val.p - b.val.p);
    const m = ranked.length; let kmax = 0;
    ranked.forEach((r, i) => { if (r.val.p <= (i + 1) / m * q) kmax = i + 1; });
    const pass = new Set(ranked.slice(0, kmax));
    for (const r of out) {
      if (!eligible.includes(r)) { r.validity = "az"; continue; }
      const same = Math.sign(r.disc.freq - r.disc.market) === Math.sign(r.val.freq - r.val.market);
      r.validity = r.disc.p >= 0.10 ? "sapma yok" : (pass.has(r) && same ? "geçerli" : "tutmadı");
    }
    out.sort((a, b) => a.pattern.localeCompare(b.pattern, "tr") || evNames.indexOf(a.event) - evNames.indexOf(b.event));
    return { rows: out, split: { disc: disc.length, val: val.length, from: val[0]?.date || null }, tested: m, valid: out.filter(r => r.validity === "geçerli").length };
  }

  // piyasa kalibrasyonu: ima edilen olasılık bandına göre gerçekleşme (1, X, 2 birlikte)
  function calibration(rows, bins = 10) {
    const acc = Array.from({ length: bins }, () => ({ n: 0, k: 0, p: 0 }));
    let margin = 0, mn = 0;
    for (const m of rows) {
      const ref = m.close || m.open, im = implied(ref), r = res(m);
      margin += im.margin; mn++;
      im.p.forEach((p, i) => { const b = Math.min(bins - 1, Math.floor(p * bins)); acc[b].n++; acc[b].p += p; if (i === r) acc[b].k++; });
    }
    let ece = 0, N = acc.reduce((a, b) => a + b.n, 0);
    const out = acc.map((b, i) => b.n ? { band: `%${i * 100 / bins}–${(i + 1) * 100 / bins}`, n: b.n, market: b.p / b.n, obs: b.k / b.n, ci: wilson(b.k, b.n) } : null).filter(Boolean);
    out.forEach(r => ece += r.n / N * Math.abs(r.market - r.obs));
    return { bins: out, ece, margin: mn ? margin / mn : null };
  }

  // benzer oranlı geçmiş maçlar: marjı ayıklanmış olasılık uzayında en yakın k maç (+ açılış verilirse hareket)
  function similar(rows, query, k = 60) {
    const qc = query.close || query.open; if (!qc || !okOdds(qc)) throw new Error("Geçerli 1-X-2 oranı girin");
    const qp = implied(qc).p, qmove = query.open && query.close ? implied(query.close).p[0] - implied(query.open).p[0] : null;
    const scored = [];
    for (const m of rows) {
      const p = implied(m.close || m.open).p;
      let d = Math.hypot(p[0] - qp[0], p[2] - qp[2]);
      if (qmove != null) { if (!(m.open && m.close)) continue; d = Math.hypot(d, 0.5 * ((implied(m.close).p[0] - implied(m.open).p[0]) - qmove)); }
      scored.push([d, m]);
    }
    scored.sort((a, b) => a[0] - b[0]);
    const near = scored.slice(0, k).map(x => x[1]);
    const n = near.length, c = [0, 0, 0];
    near.forEach(m => c[res(m)]++);
    return { n, maxDist: scored[Math.min(k, scored.length) - 1]?.[0] ?? null, query: qp,
      freq: c.map(x => n ? x / n : null), ci: c.map(x => wilson(x, n)),
      over25: n ? near.filter(m => m.hg + m.ag > 2.5).length / n : null,
      btts: n ? near.filter(m => m.hg > 0 && m.ag > 0).length / n : null,
      usedMove: qmove != null, sample: near.slice(0, 10) };
  }

  const api = { parseCSV, detectColumns, normalizeRows, implied, analyzePatterns, calibration, similar, wilson, pval, GROUPS, parseDate };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.OranCore = api;
})(typeof window !== "undefined" ? window : globalThis);
