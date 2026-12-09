"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const core = require("../site/kupon/kupon-core.js");

const now = new Date("2026-12-09T18:00:00Z");
const match = (id, fields = {}) => ({
  id, status: "upcoming", date: "2026-12-10", home: "İstanbulspor", away: "Rizespor",
  markets: { "1x2": { H: 0.60, D: 0.23, A: 0.17 } }, ...fields,
});
const league = (fixtures, fields = {}) => ({ league: "tr1", name: "Süper Lig", country: "Türkiye", fixtures, ...fields });

test("mevcut maç, yarı ve gol dağılımlarını düz olaylara çevirir", () => {
  const events = core.normalizeMarkets({
    "1x2": { H: 0.50, D: 0.27, A: 0.23 },
    ht_1x2: { H: 0.32 },
    h2_1x2: { A: 0.29 },
    ou: { "2.5": { over: 0.52, under: 0.48 } },
    ht_ou: { "0.5": 0.75 },
    h2_ou: { "1.5": 0.75 },
    btts: { yes: 0.55, no: 0.45 },
    team_goals: { H: { "1.5": 0.25 } },
    handicap: { ah: { "-0.5": 0.50, "0.25": 0.5 }, "eu_home_-1": { H: 0.2, D: 0.3, A: 0.5 } },
    dc: { "1X": 0.77 },
    htft: { "X/2": 0.11 },
    more_goals_half: { second: 0.48 },
    scores: [{ h: 1, a: 1, p: 0.13 }],
  });
  const byId = Object.fromEntries(events.map(event => [event.id, event.probability]));
  assert.equal(byId["1x2:H"], 0.5);
  assert.equal(byId["ht_1x2:H"], 0.32);
  assert.equal(byId["h2_1x2:A"], 0.29);
  assert.equal(byId["ou:2.5:over"], 0.52);
  assert.equal(byId["ht_ou:0.5:under"], 0.25);
  assert.equal(byId["h2_ou:1.5:under"], 0.25);
  assert.equal(byId["btts:yes"], 0.55);
  assert.equal(byId["score:1:1"], 0.13);
  // kapsam dışı pazarlar (çifte şans, handikap, İY/MS, takım golü) kupona girmez
  for (const k of ["team_goals:H:1.5:under", "dc:1X", "htft:X/2", "ah:-0.5:A", "handicap:eu_home_-1:D", "more_goals_half:second"]) {
    assert.equal(byId[k], undefined);
  }
});

test("korner/kart model olasılığı kupona girer, lig ortalaması girmez", () => {
  const byId = Object.fromEntries(core.normalizeMarkets({ events: {
    corners: { ou: { "9.5": { over: 0.48, under: 0.52 } } }, cards: { ou: { "4.5": { over: 0.38, under: 0.62 } } },
    red: { p: 0.13, model: true }, pen: { p: 0.19, model: false },
  } }).map(e => [e.id, e.probability]));
  assert.equal(byId["corners:9.5:over"], 0.48);
  assert.equal(byId["cards:4.5:under"], 0.62);
  assert.equal(byId["red:yes"], 0.13);
  assert.equal(byId["pen:yes"], undefined);
});

test("gerçek oran girişi model olasılığından ayrı hesaplanır", () => {
  assert.equal(core.parseOdds("1,85"), 1.85);
  assert.equal(core.parseOdds("1.85"), 1.85);
  assert.equal(core.parseOdds("abc"), null);
  assert.equal(core.parseOdds("1"), null);
  assert.equal(core.bookOdds([1.5, 2]), 3);
  assert.equal(core.bookOdds([1.5, null]), null);
  assert.ok(Math.abs(core.expectedValue(0.5, 2.2) - 0.1) < 1e-12);
});

test("korner ve kart yalnızca geçerli motor olayları sağlandığında listelenir", () => {
  const events = core.normalizeMarkets({ "1x2": { H: 110, D: -0.1, A: "0.4" } }, [
    { id: "c", category: "Korner", label: "8,5 üstü", probability: 0.52 },
    { id: "c", category: "Korner", label: "9,5 üstü", probability: 0.49 },
    { id: "k", category: "Kart", label: "4,5 üstü", probability: 0.37 },
    { id: "x", category: "Korner", label: "Eksik" },
  ]);
  assert.deepEqual(events.map(e => [e.id, e.category, e.probability]), [
    ["event:c", "Korner", 0.52], ["event:k", "Kart", 0.37],
  ]);
});

test("geçmiş, başlamış, çözümsüz ve yinelenen maçları eler", () => {
  const fixtures = core.normalizeFixtures([league([
    match("old", { date: "2026-12-08" }), match("unresolved", { status: "unresolved" }),
    match("started", { date: "2026-12-09", time_known: true, kickoff_utc: "2026-12-09T17:59:59Z" }),
    match("soon", { date: "2026-12-09", time_known: true, kickoff_utc: "2026-12-09T18:00:01Z", time: "21:00" }),
    match("today-unknown", { date: "2026-12-09" }),
    match("f", { time: "12:00", time_known: false }), match("f"), match("empty", { markets: {} }),
  ])], { now });
  assert.deepEqual(fixtures.map(f => f.id), ["soon", "today-unknown", "f"]);
  assert.equal(fixtures[0].time, "21:00");
  assert.equal(fixtures[2].time, "");
  assert.ok(fixtures.every(f => f.country === "Türkiye"));
});

test("Türkçe takım araması ve tarih, ülke, lig filtreleri birlikte çalışır", () => {
  const fixtures = core.normalizeFixtures([
    league([match("a"), match("b", { home: "Iğdır FK" })]),
    league([match("c", { date: "2026-12-11", home: "PSV" })], { league: "nl1", name: "Eredivisie", country: "Hollanda" }),
  ], { now });
  assert.deepEqual(core.filterFixtures(fixtures, { date: "2026-12-10", country: "Türkiye", league: "tr1", query: " istanbul " }).map(f => f.id), ["a"]);
  assert.deepEqual(core.filterFixtures(fixtures, { query: "ığdır" }).map(f => f.id), ["b"]);
  assert.deepEqual(core.filterFixtures(fixtures, { country: "Portekiz" }), []);
});

test("otomatik kupon yalnızca aralığa uyan en fazla üç ayrı maçtan seçim yapar", () => {
  const fixtures = core.normalizeFixtures([league([
    match("a"), match("b"), match("c"), match("d"),
  ])], { now });
  for (const [mode, pick] of [["high", 0.6], ["surprise", 0.23]]) {
    const coupon = core.autoPick(fixtures, mode);
    assert.equal(coupon.length, 3);
    assert.equal(new Set(coupon.map(p => p.match.id)).size, 3);
    assert.ok(coupon.every(p => p.event.probability === pick));
  }
  const trivial = core.normalizeFixtures([league([match("t", { markets: { "1x2": { H: 0.95, D: 0.03, A: 0.02 } } })])], { now });
  assert.deepEqual(core.autoPick(trivial, "high"), []);   // %90 üstü olay yüksek olasılık kuponuna girmez
  assert.deepEqual(core.autoPick(fixtures.slice(0, 1), "manual"), []);
  assert.deepEqual(core.autoPick([], "high"), []);
});

test("kupon olasılığı ayrı maçlardaki seçimlerin çarpımıdır; adil oran 1/olasılık", () => {
  const fixtures = core.normalizeFixtures([league([match("a"), match("b")])], { now });
  const coupon = core.autoPick(fixtures, "high");
  assert.equal(core.couponProbability([]), null);
  assert.equal(core.couponProbability([coupon[0], coupon[0]]), null);   // aynı maçtan iki seçim
  assert.ok(Math.abs(core.couponProbability(coupon) - 0.36) < 1e-12);
  assert.ok(Math.abs(core.fairOdds(0.36) - 1 / 0.36) < 1e-12);
  assert.equal(core.fairOdds(0), null);
});

test("site verisinden (fixtures.json + yarışma dosyaları) kupon grupları kurulur", () => {
  const lights = [
    { id: "a", comp: "tr1", comp_name: "Süper Lig", country: "Türkiye", kind: "league" },
    { id: "x", comp: "intl_w", comp_name: "Kadın millî maç", country: "Dünya", kind: "intl" },
    { id: "nomk", comp: "tr1", comp_name: "Süper Lig", country: "Türkiye", kind: "league" },
  ];
  const files = { tr1: new Map([["a", match("a")], ["nomk", match("nomk", { markets: null })]]),
                  intl_w: new Map([["x", match("x", { home: "Türkiye", away: "Galler" })]]) };
  const groups = core.groupsFromSite(lights, files);
  assert.deepEqual(groups.map(g => [g.league, g.name, g.country, g.fixtures.length]),
    [["tr1", "Süper Lig", "Türkiye", 1], ["intl_w", "Kadın millî maç", "Dünya", 1]]);
  const fx = core.normalizeFixtures(groups, { now });
  assert.deepEqual(fx.map(f => f.leagueId).sort(), ["intl_w", "tr1"]);
});
