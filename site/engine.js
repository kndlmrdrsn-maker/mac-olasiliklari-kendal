/* FOAM olasılık motoru — engine/model.py joint()/next_goal()/live_state(), engine/markets.py from_joint()
   ve engine/extras.py extras() ile birebir aynı matematik (tests/ eşdeğerlik sınaması).
   Tek olasılık sözleşmesi: maç önü ve canlı hesap aynı yarı-yol ölçüsünü kullanır; Dixon–Coles
   düzeltmesi maç sonu skoruna bağlı τ ile yol ağırlığı olarak uygulanır. 0. dakikada 0-0 canlı
   sonuç, maç önü dağılımıyla aynıdır. LLM veya dış servis çağrısı yoktur. */
(function (root) {
  const MAXG = 10;
  function pmf(lam) {
    const p = new Array(MAXG + 1);
    p[0] = Math.exp(-lam);
    for (let k = 1; k <= MAXG; k++) p[k] = p[k - 1] * lam / k;
    return p;
  }
  function outer(a, b) { return a.map(x => b.map(y => x * y)); }
  function state(d) { return d > 0 ? 0 : (d === 0 ? 1 : 2); }
  function zeros(r, c) { return Array.from({ length: r }, () => new Array(c).fill(0)); }

  function tauTable(lh, la, rho) {
    if (!rho) return null;
    const lo = -0.99 / Math.max(lh, la, 1e-9), hi = 0.99 * Math.min(1, 1 / Math.max(lh * la, 1e-9));
    const r = Math.min(Math.max(rho, lo), hi);
    return { "0,0": 1 - lh * la * r, "0,1": 1 + lh * r, "1,0": 1 + la * r, "1,1": 1 - r };
  }

  function joint(lh, la, half, rho, htRem, h2Rem, cur, htScore) {
    if (htRem == null) htRem = 1; if (h2Rem == null) h2Rem = 1;
    cur = cur || [0, 0];
    const tau = tauTable(lh, la, rho);
    const N = 2 * MAXG + 1 + Math.max(cur[0], cur[1]) + MAXG;
    const ft = zeros(N, N), ht = zeros(MAXG + 1 + cur[0], MAXG + 1 + cur[1]), htft = zeros(3, 3), h2 = zeros(MAXG + 1, MAXG + 1);
    const cmp = [0, 0, 0], hv = [0, 0, 0, 0, 0], baseLow = {};
    let P1, base;
    if (htScore == null) { P1 = outer(pmf(lh * half.phi_h * htRem), pmf(la * half.phi_a * htRem)); base = cur; }
    else { P1 = [[1]]; base = htScore; }
    const P2 = [0, 1, 2].map(s => outer(pmf(lh * (1 - half.phi_h) * half.k_h[s] * h2Rem),
                                         pmf(la * (1 - half.phi_a) * half.k_a[s] * h2Rem)));
    const g2 = htScore == null ? [0, 0] : [cur[0] - htScore[0], cur[1] - htScore[1]];
    for (let a = 0; a < P1.length; a++) for (let b = 0; b < P1[0].length; b++) {
      const p = P1[a][b]; if (p < 1e-14) continue;
      const H = base[0] + a, A = base[1] + b, s = state(H - A), fa = H + g2[0], fb = A + g2[1], M = P2[s], g1 = H + A;
      let tot = 0;
      for (let i = 0; i <= MAXG; i++) for (let j = 0; j <= MAXG; j++) {
        let v = p * M[i][j];
        const x = fa + i, y = fb + j;
        if (tau && x <= 1 && y <= 1) { const k = x + "," + y; baseLow[k] = (baseLow[k] || 0) + v; v *= tau[k]; }
        tot += v; ft[x][y] += v; h2[i][j] += v;
        const d = x - y; htft[s][d > 0 ? 0 : (d === 0 ? 1 : 2)] += v;
        const gh = i + g2[0], ga = j + g2[1], n2 = gh + ga;
        cmp[n2 < g1 ? 0 : (n2 === g1 ? 1 : 2)] += v;
        if (g1 > 0 && n2 > 0) hv[0] += v;
        if (H > 0 && gh > 0) hv[1] += v;
        if (A > 0 && ga > 0) hv[2] += v;
        if (H > A && gh > ga) hv[3] += v;
        if (A > H && ga > gh) hv[4] += v;
      }
      ht[H][A] += tot;
    }
    let Z = 0; ft.forEach(r => r.forEach(v => Z += v));
    const nz = M => M.forEach(r => r.forEach((v, j) => r[j] = v / Z));
    nz(ft); nz(ht); nz(htft); nz(h2);
    return { ft, ht, htft, h2, half_cmp: cmp.map(v => v / Z),
             halves: { goal_both: hv[0] / Z, home_scores_both: hv[1] / Z, away_scores_both: hv[2] / Z, home_wins_both: hv[3] / Z, away_wins_both: hv[4] / Z },
             dc: { tau, baseLow, Z } };
  }

  function nextGoal(lh, la, half, htRem, h2Rem, cur, htScore, dc) {
    cur = cur || [0, 0];
    let a1 = 0, b1 = 0, s;
    if (htScore == null) { a1 = lh * half.phi_h * htRem; b1 = la * half.phi_a * htRem; s = state(cur[0] - cur[1]); }
    else s = state(htScore[0] - htScore[1]);
    const a2 = lh * (1 - half.phi_h) * half.k_h[s] * h2Rem, b2 = la * (1 - half.phi_a) * half.k_a[s] * h2Rem;
    const t1 = a1 + b1, t2 = a2 + b2, e1 = Math.exp(-t1), e2 = Math.exp(-t2);
    let ph = (t1 > 0 ? a1 / t1 * (1 - e1) : 0) + e1 * (t2 > 0 ? a2 / t2 * (1 - e2) : 0);
    let pa = (t1 > 0 ? b1 / t1 * (1 - e1) : 0) + e1 * (t2 > 0 ? b2 / t2 * (1 - e2) : 0);
    let pn = e1 * e2;
    if (dc && dc.tau) {
      for (const k in dc.baseLow) {
        const [x, y] = k.split(",").map(Number), c = (dc.tau[k] - 1) * dc.baseLow[k], dx = x - cur[0], dy = y - cur[1];
        if (dx === 0 && dy === 0) pn += c; else if (dx === 1 && dy === 0) ph += c; else if (dx === 0 && dy === 1) pa += c;
        else if (dx === 1 && dy === 1) { ph += c / 2; pa += c / 2; }
      }
      ph /= dc.Z; pa /= dc.Z; pn /= dc.Z;
    }
    return { H: ph, A: pa, none: pn };
  }

  // stop = [ilk yarı, ikinci yarı] beklenen uzatma dakikası (veriden ölçülür). Dakika > 90+u2 = maç bitti.
  function liveState(minute, cur, htScore, stop) {
    const [u1, u2] = stop || [0, 0];
    const t = Math.max(0, +minute);
    if (t < 45 && htScore == null) return { htRem: (45 + u1 - t) / (45 + u1), h2Rem: 1, cur, htScore: null };
    return { htRem: 0, h2Rem: Math.max(0, (90 + u2 - Math.max(t, 45)) / (45 + u2)), cur, htScore: htScore == null ? cur : htScore };
  }

  function markets(J) {
    const ft = J.ft; let H = 0, D = 0, A = 0, bt = 0; const tot = new Array(2 * ft.length).fill(0);
    const scores = [];
    for (let i = 0; i < ft.length; i++) for (let j = 0; j < ft[i].length; j++) {
      const v = ft[i][j]; if (!v) continue;
      if (i > j) H += v; else if (i === j) D += v; else A += v;
      if (i > 0 && j > 0) bt += v; tot[i + j] += v;
      if (v > 1e-4) scores.push([i, j, v]);
    }
    scores.sort((x, y) => y[2] - x[2]);
    const ou = {}; [0.5, 1.5, 2.5, 3.5, 4.5, 5.5].forEach(l => { let o = 0; tot.forEach((v, k) => { if (k > l) o += v; }); ou[l] = o; });
    let hH = 0, hD = 0, hA = 0; J.ht.forEach((r, i) => r.forEach((v, j) => { if (i > j) hH += v; else if (i === j) hD += v; else hA += v; }));
    return { x: { H, D, A }, btts: bt, ou, scores: scores.slice(0, 6), ht: { H: hH, D: hD, A: hA } };
  }

  // params: { lh, la, half, rho, stop } — maç önü tahminiyle aynı parametreler
  function live(params, minute, cur, htScore) {
    const st = liveState(minute, cur, htScore, params.stop);
    const J = joint(params.lh, params.la, params.half, params.rho || 0, st.htRem, st.h2Rem, st.cur, st.htScore);
    const m = markets(J);
    m.next = nextGoal(params.lh, params.la, params.half, st.htRem, st.h2Rem, st.cur, st.htScore, J.dc);
    m.state = st;
    return m;
  }

  function sumIf(M, f) { let s = 0; M.forEach((r, i) => r.forEach((v, j) => { if (f(i, j)) s += v; })); return s; }

  function fromJoint(J) {
    const ft = J.ft, ht = J.ht, h2 = J.h2, o = {};
    const pH = sumIf(ft, (i, j) => i > j), pD = sumIf(ft, (i, j) => i === j), pA = sumIf(ft, (i, j) => i < j);
    o["1x2"] = { H: pH, D: pD, A: pA };
    o.dc = { "1X": pH + pD, "12": pH + pA, "X2": pD + pA };
    o.ou = {}; [0.5, 1.5, 2.5, 3.5, 4.5].forEach(l => o.ou[String(l)] = { over: sumIf(ft, (i, j) => i + j > l), under: sumIf(ft, (i, j) => i + j < l) });
    const bt = sumIf(ft, (i, j) => i > 0 && j > 0); o.btts = { yes: bt, no: 1 - bt };
    o.team_goals = { H: {}, A: {} };
    [0.5, 1.5, 2.5].forEach(l => { o.team_goals.H[String(l)] = sumIf(ft, (i) => i > l); o.team_goals.A[String(l)] = sumIf(ft, (i, j) => j > l); });
    o.xg = { H: ft.reduce((s, r, i) => s + i * r.reduce((a, b) => a + b, 0), 0),
             A: ft.reduce((s, r) => s + r.reduce((a, v, j) => a + j * v, 0), 0) };
    o.handicap = { "eu_home_-1": { H: sumIf(ft, (i, j) => i - j > 1), D: sumIf(ft, (i, j) => i - j === 1), A: sumIf(ft, (i, j) => i - j < 1) },
                   "eu_home_+1": { H: sumIf(ft, (i, j) => i - j > -1), D: sumIf(ft, (i, j) => i - j === -1), A: sumIf(ft, (i, j) => i - j < -1) },
                   ah: {} };
    [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5].forEach(l => o.handicap.ah[String(l)] = sumIf(ft, (i, j) => i - j + l > 0));
    const flat = []; for (let i = 0; i < 9; i++) for (let j = 0; j < 9; j++) flat.push([i, j, ft[i][j]]);
    flat.sort((x, y) => y[2] - x[2]);
    o.scores = flat.slice(0, 8).map(x => ({ h: x[0], a: x[1], p: x[2] }));
    o.score_grid = ft.slice(0, 6).map(r => r.slice(0, 6));
    o.score_other = 1 - o.score_grid.reduce((s, r) => s + r.reduce((a, b) => a + b, 0), 0);
    o.ht_1x2 = { H: sumIf(ht, (i, j) => i > j), D: sumIf(ht, (i, j) => i === j), A: sumIf(ht, (i, j) => i < j) };
    o.ht_ou = {}; [0.5, 1.5, 2.5].forEach(l => o.ht_ou[String(l)] = sumIf(ht, (i, j) => i + j > l));
    const lab = ["1", "X", "2"]; o.htft = {};
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) o.htft[lab[i] + "/" + lab[j]] = J.htft[i][j];
    o.h2_1x2 = { H: sumIf(h2, (i, j) => i > j), D: sumIf(h2, (i, j) => i === j), A: sumIf(h2, (i, j) => i < j) };
    o.h2_ou = {}; [0.5, 1.5, 2.5].forEach(l => o.h2_ou[String(l)] = sumIf(h2, (i, j) => i + j > l));
    o.more_goals_half = { first: J.half_cmp[0], equal: J.half_cmp[1], second: J.half_cmp[2] };
    return o;
  }

  const BUCKETS = ["0-15", "16-30", "31-45+", "46-60", "61-75", "76-90+"];
  function extras(lh, la, half, J, timing, penShare) {
    const ft = J.ft, o = {};
    o.total_goals = [0, 1, 2, 3, 4, 5].map(k => sumIf(ft, (i, j) => i + j === k)).concat([sumIf(ft, (i, j) => i + j >= 6)]);
    o.margin = { "H3+": sumIf(ft, (i, j) => i - j >= 3), H2: sumIf(ft, (i, j) => i - j === 2), H1: sumIf(ft, (i, j) => i - j === 1),
                 D: sumIf(ft, (i, j) => i === j), A1: sumIf(ft, (i, j) => i - j === -1), A2: sumIf(ft, (i, j) => i - j === -2),
                 "A3+": sumIf(ft, (i, j) => i - j <= -3) };
    const pH = sumIf(ft, (i, j) => i > j), pA = sumIf(ft, (i, j) => i < j);
    o.dnb = { H: pH / (pH + pA), A: pA / (pH + pA) };
    o.clean_sheet = { H: sumIf(ft, (i, j) => j === 0), A: sumIf(ft, (i) => i === 0) };
    o.win_to_nil = { H: sumIf(ft, (i, j) => j === 0 && i > 0), A: sumIf(ft, (i, j) => i === 0 && j > 0) };
    o.odd_even = { odd: sumIf(ft, (i, j) => (i + j) % 2 === 1), even: sumIf(ft, (i, j) => (i + j) % 2 === 0) };
    o.first_goal = nextGoal(lh, la, half, 1, 1, [0, 0], null, J.dc);
    o.halves = Object.assign({}, J.halves);
    if (timing) {
      const P1 = outer(pmf(lh * half.phi_h), pmf(la * half.phi_a)), pst = [0, 0, 0];
      P1.forEach((r, a) => r.forEach((p, b) => pst[state(a - b)] += p));
      const t1 = lh * half.phi_h + la * half.phi_a;
      const t2 = [0, 1, 2].map(s => lh * (1 - half.phi_h) * half.k_h[s] + la * (1 - half.phi_a) * half.k_a[s]);
      const pb = [0, 1, 2].map(k => 1 - Math.exp(-t1 * timing[k]))
        .concat([3, 4, 5].map(k => [0, 1, 2].reduce((a, s) => a + pst[s] * (1 - Math.exp(-t2[s] * timing[k])), 0)));
      let cum = []; let nog = 1;
      for (let k = 0; k < 6; k++) { nog *= Math.exp(-(k < 3 ? t1 : t2[1]) * timing[k]); cum.push(1 - nog); }
      const sc = cum[5] > 0 ? (1 - ft[0][0]) / cum[5] : 1;
      cum = cum.map(c => Math.min(1, c * sc));
      o.timing = { buckets: BUCKETS, goal_in: pb, first_goal_by: cum };
    }
    if (penShare) o.penalty_goal = 1 - Math.exp(-penShare * (lh + la));
    return o;
  }

  function analyze(lh, la, half, rho, timing, penShare) {
    const J = joint(lh, la, half, rho || 0, 1, 1, [0, 0], null);
    const m = fromJoint(J);
    m.extras = extras(lh, la, half, J, timing, penShare);
    m.lh = lh; m.la = la;
    return m;
  }

  function eloRates(coef, d) { return [Math.exp(coef[0] + coef[1] * d), Math.exp(coef[2] - coef[3] * d)]; }

  const api = { joint, nextGoal, liveState, markets, live, analyze, eloRates, tauTable, MAXG };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FOAM = api;
})(typeof window !== "undefined" ? window : globalThis);
