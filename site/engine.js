/* FOAM canlı hesap motoru — engine/model.py joint()/next_goal() ile birebir aynı matematik.
   Tarayıcıda yalnızca ham parametrelerden (λ, yarı parametreleri) hesap yapar; LLM veya dış
   servis çağrısı yoktur. Eşdeğerlik tests/test_js_parity.py ile sınanır. */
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

  function joint(lh, la, half, rho, htRem, h2Rem, cur, htScore) {
    cur = cur || [0, 0];
    const N = 2 * MAXG + 1 + Math.max(cur[0], cur[1]) + MAXG;
    const ft = zeros(N, N), ht = zeros(MAXG + 1 + cur[0], MAXG + 1 + cur[1]);
    const htft = zeros(3, 3);
    let P1, base;
    if (htScore == null) { P1 = outer(pmf(lh * half.phi_h * htRem), pmf(la * half.phi_a * htRem)); base = cur; }
    else { P1 = [[1]]; base = htScore; }
    const P2 = [0, 1, 2].map(s => outer(pmf(lh * (1 - half.phi_h) * half.k_h[s] * h2Rem),
                                         pmf(la * (1 - half.phi_a) * half.k_a[s] * h2Rem)));
    const off = htScore == null ? [0, 0] : [cur[0] - htScore[0], cur[1] - htScore[1]];
    for (let a = 0; a < P1.length; a++) for (let b = 0; b < P1[0].length; b++) {
      const p = P1[a][b]; if (p < 1e-14) continue;
      const H = base[0] + a, A = base[1] + b; ht[H][A] += p;
      const s = state(H - A), fa = H + off[0], fb = A + off[1], M = P2[s];
      for (let i = 0; i <= MAXG; i++) for (let j = 0; j <= MAXG; j++) {
        const v = p * M[i][j]; ft[fa + i][fb + j] += v;
        const d = fa + i - (fb + j); htft[s][d > 0 ? 0 : (d === 0 ? 1 : 2)] += v;
      }
    }
    if (rho && htRem === 1 && h2Rem === 1 && cur[0] === 0 && cur[1] === 0 && htScore == null) {
      const adj = [[0, 0, 1 - lh * la * rho], [0, 1, 1 + lh * rho], [1, 0, 1 + la * rho], [1, 1, 1 - rho]];
      for (const [x, y, t] of adj) ft[x][y] *= t;
      let s = 0; ft.forEach(r => r.forEach(v => s += v)); ft.forEach(r => r.forEach((v, j) => r[j] = v / s));
    }
    return { ft, ht, htft };
  }

  function nextGoal(lh, la, half, htRem, h2Rem, cur, htScore) {
    let a1 = 0, b1 = 0, s;
    if (htScore == null) { a1 = lh * half.phi_h * htRem; b1 = la * half.phi_a * htRem; s = state(cur[0] - cur[1]); }
    else s = state(htScore[0] - htScore[1]);
    const a2 = lh * (1 - half.phi_h) * half.k_h[s] * h2Rem, b2 = la * (1 - half.phi_a) * half.k_a[s] * h2Rem;
    const t1 = a1 + b1, t2 = a2 + b2, e1 = Math.exp(-t1), e2 = Math.exp(-t2);
    const ph = (t1 > 0 ? a1 / t1 * (1 - e1) : 0) + e1 * (t2 > 0 ? a2 / t2 * (1 - e2) : 0);
    const pa = (t1 > 0 ? b1 / t1 * (1 - e1) : 0) + e1 * (t2 > 0 ? b2 / t2 * (1 - e2) : 0);
    return { H: ph, A: pa, none: e1 * e2 };
  }

  function liveState(minute, cur, htScore) {
    const t = Math.max(0, Math.min(90, +minute));
    if (t < 45 && htScore == null) return { htRem: (45 - t) / 45, h2Rem: 1, cur, htScore: null };
    return { htRem: 0, h2Rem: (90 - Math.max(t, 45)) / 45, cur, htScore: htScore == null ? cur : htScore };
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

  function live(params, minute, cur, htScore) {
    const st = liveState(minute, cur, htScore);
    const J = joint(params.lh, params.la, params.half, 0, st.htRem, st.h2Rem, st.cur, st.htScore);
    const m = markets(J);
    m.next = nextGoal(params.lh, params.la, params.half, st.htRem, st.h2Rem, st.cur, st.htScore);
    m.state = st;
    return m;
  }


  /* ---- Maç önü tam analiz: engine/model.py joint() + engine/markets.py from_joint()
     + engine/extras.py extras() ile birebir aynı (tests/test_engine.py eşdeğerlik sınaması). */
  function jointFull(lh, la, half, rho) {
    const N = 2 * MAXG + 1 + MAXG;
    const ft = zeros(N, N), ht = zeros(MAXG + 1, MAXG + 1), htft = zeros(3, 3), h2 = zeros(MAXG + 1, MAXG + 1);
    const P1 = outer(pmf(lh * half.phi_h), pmf(la * half.phi_a));
    const P2 = [0, 1, 2].map(s => outer(pmf(lh * (1 - half.phi_h) * half.k_h[s]), pmf(la * (1 - half.phi_a) * half.k_a[s])));
    const T2 = P2.map(M => { const t = new Array(2 * MAXG + 1).fill(0); M.forEach((r, i) => r.forEach((v, j) => t[i + j] += v)); return t; });
    const cmp = [0, 0, 0];
    for (let a = 0; a <= MAXG; a++) for (let b = 0; b <= MAXG; b++) {
      const p = P1[a][b]; if (p < 1e-14) continue;
      ht[a][b] += p; const s = state(a - b), M = P2[s];
      for (let i = 0; i <= MAXG; i++) for (let j = 0; j <= MAXG; j++) { const v = p * M[i][j]; ft[a + i][b + j] += v; h2[i][j] += v; }
      const g1 = a + b, t = T2[s]; let lo = 0, hi = 0;
      for (let k = 0; k < t.length; k++) { if (k < g1) lo += t[k]; else if (k > g1) hi += t[k]; }
      cmp[0] += p * lo; cmp[1] += p * (g1 < t.length ? t[g1] : 0); cmp[2] += p * hi;
    }
    let scale = null;
    if (rho) {
      const old = ft.map(r => r.slice());
      const adj = [[0, 0, 1 - lh * la * rho], [0, 1, 1 + lh * rho], [1, 0, 1 + la * rho], [1, 1, 1 - rho]];
      for (const [x, y, t] of adj) ft[x][y] *= t;
      let sm = 0; ft.forEach(r => r.forEach(v => sm += v)); ft.forEach(r => r.forEach((v, j) => r[j] = v / sm));
      scale = ft.map((r, i) => r.map((v, j) => old[i][j] > 0 ? v / old[i][j] : 1));
    }
    for (let a = 0; a <= MAXG; a++) for (let b = 0; b <= MAXG; b++) {
      const p = P1[a][b]; if (p < 1e-14) continue;
      const s = state(a - b), M = P2[s];
      for (let i = 0; i <= MAXG; i++) for (let j = 0; j <= MAXG; j++) {
        let v = p * M[i][j]; if (scale) v *= scale[a + i][b + j];
        const d = a + i - (b + j); htft[s][d > 0 ? 0 : (d === 0 ? 1 : 2)] += v;
      }
    }
    if (scale) {
      const col = [0, 0, 0], row = [0, 0, 0];
      ft.forEach((r, i) => r.forEach((v, j) => col[i > j ? 0 : (i === j ? 1 : 2)] += v));
      ht.forEach((r, i) => r.forEach((v, j) => row[i > j ? 0 : (i === j ? 1 : 2)] += v));
      for (let it = 0; it < 200; it++) {
        for (let i = 0; i < 3; i++) { const rs = htft[i][0] + htft[i][1] + htft[i][2]; for (let j = 0; j < 3; j++) htft[i][j] *= row[i] / rs; }
        for (let j = 0; j < 3; j++) { const cs = htft[0][j] + htft[1][j] + htft[2][j]; for (let i = 0; i < 3; i++) htft[i][j] *= col[j] / cs; }
        let e = 0; for (let i = 0; i < 3; i++) e = Math.max(e, Math.abs(htft[i][0] + htft[i][1] + htft[i][2] - row[i]));
        if (e < 1e-10) break;
      }
    }
    return { ft, ht, htft, h2, half_cmp: cmp, P1, P2 };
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
    o.first_goal = nextGoal(lh, la, half, 1, 1, [0, 0], null);
    const P1 = J.P1, P2 = J.P2;
    const g = P2.map(M => 1 - M[0][0]), hh = P2.map(M => 1 - M[0].reduce((a, b) => a + b, 0)),
          aa = P2.map(M => 1 - M.reduce((a, r) => a + r[0], 0)),
          hw = P2.map(M => sumIf(M, (i, j) => i > j)), aw = P2.map(M => sumIf(M, (i, j) => i < j));
    let both = 0, hb = 0, ab = 0, hwb = 0, awb = 0; const pst = [0, 0, 0];
    for (let a = 0; a < P1.length; a++) for (let b = 0; b < P1[a].length; b++) {
      const p = P1[a][b], s = state(a - b); pst[s] += p;
      if (a + b > 0) both += p * g[s]; if (a > 0) hb += p * hh[s]; if (b > 0) ab += p * aa[s];
      if (a > b) hwb += p * hw[s]; if (b > a) awb += p * aw[s];
    }
    o.halves = { goal_both: both, home_scores_both: hb, away_scores_both: ab, home_wins_both: hwb, away_wins_both: awb };
    if (timing) {
      const t1 = lh * half.phi_h + la * half.phi_a;
      const t2 = [0, 1, 2].map(s => lh * (1 - half.phi_h) * half.k_h[s] + la * (1 - half.phi_a) * half.k_a[s]);
      const pb = [0, 1, 2].map(k => 1 - Math.exp(-t1 * timing[k]))
        .concat([3, 4, 5].map(k => [0, 1, 2].reduce((a, s) => a + pst[s] * (1 - Math.exp(-t2[s] * timing[k])), 0)));
      const cum = []; let nog = 1;
      for (let k = 0; k < 6; k++) { nog *= Math.exp(-(k < 3 ? t1 : t2[1]) * timing[k]); cum.push(1 - nog); }
      o.timing = { buckets: BUCKETS, goal_in: pb, first_goal_by: cum };
    }
    if (penShare) o.penalty_goal = 1 - Math.exp(-penShare * (lh + la));
    return o;
  }

  function analyze(lh, la, half, rho, timing, penShare) {
    const J = jointFull(lh, la, half, rho || 0);
    const m = fromJoint(J);
    m.extras = extras(lh, la, half, J, timing, penShare);
    m.lh = lh; m.la = la;
    return m;
  }

  function eloRates(coef, d) { return [Math.exp(coef[0] + coef[1] * d), Math.exp(coef[2] - coef[3] * d)]; }

  const api = { joint, nextGoal, liveState, markets, live, analyze, jointFull, eloRates, MAXG };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FOAM = api;
})(typeof window !== "undefined" ? window : globalThis);
