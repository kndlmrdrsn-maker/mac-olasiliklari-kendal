"use strict";
// Oran örüntüsü motoru: matematik ve doğrulama sınamaları (sentetik veri yalnızca test içindir; sitede kullanılmaz)
const test = require("node:test");
const assert = require("node:assert/strict");
const C = require("../site/oran/oran-core.js");

function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); }

// p = gerçek olasılıklar; oranlar %5 marjla adil. planted: beraberlik oranı 3,0–3,2 bandında beraberlik gerçekte +12 puan
function synth(n, seed, planted) {
  const r = rng(seed), lines = ["Date,HomeTeam,AwayTeam,FTHG,FTAG,B365H,B365D,B365A,B365CH,B365CD,B365CA"];
  const d0 = Date.UTC(2015, 0, 1);
  for (let i = 0; i < n; i++) {
    let ph = 0.25 + 0.4 * r(), pd = 0.22 + 0.1 * r(), pa = 1 - ph - pd;
    const odds = [ph, pd, pa].map(p => +(1 / (p * 1.05)).toFixed(2));
    const open = odds.map(o => +(o * (0.97 + 0.06 * r())).toFixed(2));
    let true_ = [ph, pd, pa];
    if (planted && odds[1] >= 3.0 && odds[1] < 3.2) true_ = [ph - 0.06, pd + 0.12, pa - 0.06];
    const u = r(), res = u < true_[0] ? 0 : u < true_[0] + true_[1] ? 1 : 2;
    const g = res === 0 ? [1 + Math.floor(r() * 3), Math.floor(r() * 1)] : res === 1 ? [1, 1] : [0, 1 + Math.floor(r() * 2)];
    const dt = new Date(d0 + i * 86400000 / 3), dd = `${String(dt.getUTCDate()).padStart(2, "0")}/${String(dt.getUTCMonth() + 1).padStart(2, "0")}/${dt.getUTCFullYear()}`;
    lines.push([dd, "A" + (i % 20), "B" + (i % 17), g[0], g[1], ...open, ...odds].join(","));
  }
  return lines.join("\n");
}

test("CSV: tırnak, noktalı virgül ve BOM; football-data sütunları tanınır ve açılış/kapanış aynı şirketten eşlenir", () => {
  const t = C.parseCSV('﻿Date;HomeTeam;AwayTeam;FTHG;FTAG;AvgH;B365H;B365D;B365A;B365CH;B365CD;B365CA\n01/08/2025;"Kasımpaşa; SK";Eyüp;2;1;2,1;2.0;3.4;3.6;1.9;3.5;4.0\n');
  assert.equal(t.length, 2);
  assert.equal(t[1][1], "Kasımpaşa; SK");
  const map = C.detectColumns(t[0]);
  assert.equal(t[0][map.oH], "B365H");   // AvgH değil: kapanış B365CH olduğu için
  const { rows, report } = C.normalizeRows(t);
  assert.equal(report.used, 1);
  assert.equal(rows[0].date, "2025-08-01");
  assert.deepEqual(rows[0].open, [2.0, 3.4, 3.6]);
  assert.deepEqual(rows[0].close, [1.9, 3.5, 4.0]);
});

test("bozuk satırlar sayılır ve dışarıda bırakılır; veri uydurulmaz", () => {
  const t = C.parseCSV("Date,FTHG,FTAG,B365H,B365D,B365A\nxx,1,0,2,3,4\n01/01/2020,,0,2,3,4\n02/01/2020,1,1,0.5,3,4\n03/01/2020,2,0,2,3.2,3.9\n");
  const { rows, report } = C.normalizeRows(t);
  assert.deepEqual(report.dropped, { tarih: 1, skor: 1, oran: 1 });
  assert.equal(rows.length, 1);
});

test("marjı ayıklanmış olasılık ve Wilson aralığı", () => {
  const im = C.implied([2.0, 3.5, 4.0]);
  assert.ok(Math.abs(im.p.reduce((a, b) => a + b, 0) - 1) < 1e-12);
  assert.ok(Math.abs(im.margin - (0.5 + 1 / 3.5 + 0.25 - 1)) < 1e-12);
  const [lo, hi] = C.wilson(50, 100);
  assert.ok(lo < 0.5 && hi > 0.5 && Math.abs(lo - 0.4038) < 1e-3);
});

test("yerleştirilmiş gerçek örüntü bulunur ve sonraki dönemde de geçerli çıkar", () => {
  const { rows } = C.normalizeRows(C.parseCSV(synth(6000, 3, true)));
  const a = C.analyzePatterns(rows, "draw");
  const hit = a.rows.find(r => r.pattern === "3,00–3,20" && r.event === "X");
  assert.ok(hit, "örüntü satırı yok");
  assert.equal(hit.validity, "geçerli");
  assert.ok(hit.diff > 0.07 && hit.val.freq > hit.val.market);
});

test("adil oranlı rastgele veride sahte örüntü üretilmez (çoklu karşılaştırma koruması)", () => {
  let valid = 0;
  for (const seed of [11, 12, 13]) {
    const { rows } = C.normalizeRows(C.parseCSV(synth(4000, seed, false)));
    for (const g of ["fav", "draw", "combo", "move"]) valid += C.analyzePatterns(rows, g).valid;
  }
  assert.ok(valid <= 1, `sahte geçerli örüntü sayısı ${valid}`);
});

test("piyasa kalibrasyonu ve benzer maçlar", () => {
  const { rows } = C.normalizeRows(C.parseCSV(synth(3000, 5, false)));
  const c = C.calibration(rows);
  assert.ok(c.ece < 0.05 && c.margin > 0.04 && c.margin < 0.06);
  const s = C.similar(rows, { close: [2.0, 3.4, 3.8] }, 80);
  assert.equal(s.n, 80);
  assert.ok(Math.abs(s.freq.reduce((a, b) => a + b, 0) - 1) < 1e-12);
  const s2 = C.similar(rows, { close: [2.0, 3.4, 3.8], open: [2.2, 3.4, 3.4] }, 50);
  assert.ok(s2.usedMove && s2.n === 50);
  assert.throws(() => C.similar(rows, { close: [0.5, 3, 4] }));
});
