(function (root) {
  "use strict";

  const outcomes = { H: "Ev sahibi", D: "Beraberlik", A: "Deplasman" };
  const number = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });
  // %90 üstü olaylar (ör. +2,5 handikap) kupona bilgi katmaz: yüksek olasılık kuponu %60–90 aralığından seçer
  const threshold = { high: [0.60, 0.90], surprise: [0.20, 0.40] };
  const validProbability = p => typeof p === "number" && p >= 0 && p <= 1;
  const lineLabel = line => number.format(Number(line));

  function normalizeMarkets(markets = {}, extra = []) {
    const events = new Map();
    const add = (id, category, label, probability) => {
      if (validProbability(probability) && !events.has(id)) {
        events.set(id, { id, category, label, probability });
      }
    };

    const results = (key, category) => {
      for (const [code, label] of Object.entries(outcomes)) {
        add(key + ":" + code, category, label, markets[key]?.[code]);
      }
    };

    const totals = (key, category, lines, overOnly = false) => {
      for (const [line, value] of Object.entries(lines ?? {})) {
        if (!line.trim() || !Number.isFinite(Number(line))) continue;
        const over = overOnly ? value : value?.over;
        const under = overOnly && validProbability(over) ? 1 - over : value?.under;
        add(key + ":" + line + ":over", category, lineLabel(line) + " üstü", over);
        add(key + ":" + line + ":under", category, lineLabel(line) + " altı", under);
      }
    };

    results("1x2", "Maç sonucu");
    results("ht_1x2", "İlk yarı sonucu");
    results("h2_1x2", "İkinci yarı sonucu");
    totals("ou", "Toplam gol", markets.ou);
    totals("ht_ou", "İlk yarı toplam gol", markets.ht_ou, true);
    totals("h2_ou", "İkinci yarı toplam gol", markets.h2_ou, true);

    add("btts:yes", "Karşılıklı gol", "Var", markets.btts?.yes);
    add("btts:no", "Karşılıklı gol", "Yok", markets.btts?.no);
    // korner, kart, penaltı, duran top: yalnızca sınavı geçen model olasılıkları (lig ortalaması kupona girmez)
    const ev = markets.events || {};
    totals("corners", "Toplam korner", ev.corners?.ou);
    totals("cards", "Toplam sarı kart", ev.cards?.ou);
    if (ev.red?.model) add("red:yes", "Kırmızı kart", "Var", ev.red.p);
    if (ev.pen?.model) add("pen:yes", "Penaltı", "Var", ev.pen.p);
    if (ev.sp?.model) add("sp:yes", "Duran toptan gol", "Var", ev.sp.p);

    for (const score of Array.isArray(markets.scores) ? markets.scores : []) {
      if (Number.isInteger(score?.h) && score.h >= 0 && Number.isInteger(score.a) && score.a >= 0) {
        add("score:" + score.h + ":" + score.a, "Doğru skor", score.h + "–" + score.a, score.p);
      }
    }

    for (const event of Array.isArray(extra) ? extra : []) {
      if (typeof event?.id === "string" && event.id.trim()
          && typeof event.category === "string" && event.category.trim()
          && typeof event.label === "string" && event.label.trim()) {
        add("event:" + event.id, event.category, event.label, event.probability);
      }
    }
    return [...events.values()];
  }

  function normalizeFixtures(leagues, { now = new Date() } = {}) {
    const today = new Intl.DateTimeFormat("sv-SE", {
      timeZone: "Europe/Istanbul", year: "numeric", month: "2-digit", day: "2-digit",
    }).format(now);
    const fixtures = new Map();
    for (const league of leagues) {
      for (const match of Array.isArray(league.fixtures) ? league.fixtures : []) {
        if (match?.status !== "upcoming" || typeof match.id !== "string" || !match.id.trim()
            || !/^\d{4}-\d{2}-\d{2}$/.test(match.date) || !Number.isFinite(Date.parse(match.date))
            || typeof match.home !== "string" || !match.home.trim()
            || typeof match.away !== "string" || !match.away.trim()) continue;
        const kickoff = Date.parse(match.kickoff_utc);
        const hasKickoff = match.time_known === true && Number.isFinite(kickoff);
        if (hasKickoff ? kickoff <= now.getTime() : match.date < today) continue;
        const events = normalizeMarkets(match.markets ?? {}, match.events);
        if (!events.length || fixtures.has(match.id)) continue;
        fixtures.set(match.id, {
          id: match.id, home: match.home, away: match.away, date: match.date,
          time: hasKickoff && /^\d{2}:\d{2}$/.test(match.time) ? match.time : "",
          country: league.country || "Ülke bilgisi yok",
          leagueId: league.league, league: league.name,
          events,
        });
      }
    }
    return [...fixtures.values()].sort((a, b) =>
      a.date.localeCompare(b.date) || (a.time || "99").localeCompare(b.time || "99")
      || a.league.localeCompare(b.league, "tr") || a.home.localeCompare(b.home, "tr"));
  }

  function filterFixtures(fixtures, { date, country, league, query }) {
    const search = (query ?? "").trim().toLocaleLowerCase("tr");
    return fixtures.filter(match => (!date || match.date === date)
      && (!country || match.country === country)
      && (!league || match.leagueId === league)
      && (!search || (match.home + " " + match.away).toLocaleLowerCase("tr").includes(search)));
  }

  function autoPick(fixtures, mode, limit = 3) {
    const range = threshold[mode];
    if (!range) return [];
    const [low, high] = range;
    const best = fixtures.flatMap(match => {
      const events = match.events.filter(event => event.probability >= low && event.probability <= high);
      const event = events.reduce((choice, next) => {
        if (!choice) return next;
        const difference = next.probability - choice.probability;
        return (mode === "high" ? difference > 0 : difference < 0) ? next : choice;
      }, null);
      return event ? [{ match, event }] : [];
    });
    const direction = mode === "high" ? -1 : 1;
    return best.sort((a, b) => direction * (a.event.probability - b.event.probability)).slice(0, limit);
  }

  // Farklı maçlardaki seçimler bağımsız kabul edilir: kuponun tutma olasılığı = olasılıkların çarpımı.
  // Aynı maçtan iki seçim (bağımlı olaylar) kabul edilmez.
  function couponProbability(selections) {
    if (!selections.length || new Set(selections.map(item => item.match.id)).size !== selections.length) return null;
    let p = 1;
    for (const { event } of selections) {
      if (!validProbability(event.probability)) return null;
      p *= event.probability;
    }
    return p;
  }

  const fairOdds = p => (validProbability(p) && p > 0 ? 1 / p : null);

  // Site verisinden kupon girdisi: fixtures.json (yarışma, ülke) + yarışma dosyaları (pazarlar)
  function groupsFromSite(lights, files) {
    const groups = new Map();
    for (const l of Array.isArray(lights) ? lights : []) {
      const full = files[l.comp]?.get(l.id);
      if (!full || !full.markets) continue;
      if (!groups.has(l.comp)) groups.set(l.comp, { league: l.comp, name: l.kind === "intl" ? (l.comp_name || "Millî maç") : l.comp_name,
        country: l.country, fixtures: [] });
      groups.get(l.comp).fixtures.push(full);
    }
    return [...groups.values()];
  }

  // Kullanıcının girdiği gerçek oran: "1,85" ya da "1.85"; 1,01–1000 arası
  function parseOdds(text) {
    if (typeof text !== "string" || !text.trim()) return null;
    const v = Number(text.trim().replace(",", "."));
    return Number.isFinite(v) && v >= 1.01 && v <= 1000 ? v : null;
  }
  // Girilen oranlarla kupon oranı (çarpım); bir seçimde oran yoksa hesaplanmaz
  function bookOdds(list) {
    if (!list.length || list.some(o => o === null)) return null;
    return list.reduce((a, b) => a * b, 1);
  }
  // Beklenen değer: model olasılığı × girilen oran − 1 (pozitifse model oranı değerli görür)
  function expectedValue(p, odds) {
    return validProbability(p) && odds ? p * odds - 1 : null;
  }

  const api = { parseOdds, bookOdds, expectedValue, normalizeMarkets, normalizeFixtures, filterFixtures, autoPick, couponProbability, fairOdds, groupsFromSite };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.KuponCore = api;
})(globalThis);
