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

  const api = { joint, nextGoal, liveState, markets, live, MAXG };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FOAM = api;
})(typeof window !== "undefined" ? window : globalThis);
