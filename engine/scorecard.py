"""Tahmin kategorisi bazında başarı karnesi (geçmiş maçlarda kronolojik sınav ve ileriye dönük kayıt).

Her sınav kaydı o haftanın modeliyle üretilmiş λ'ları, yarı parametrelerini ve ρ'yu taşır; bütün pazarlar
bu parametrelerden model.joint() ile yeniden hesaplanır (yayımlanan maç önü tahminiyle aynı matematik).

Kategori başına:
  * n, doğru, yanlış, başarı % : modelin en olası seçeneği gerçekleşti mi
  * log loss ve Brier (düşük = iyi) ile aynı kategoride lig frekansı (bilgisiz temel) log loss'u
  * ECE: seçilen seçeneğin olasılığı ile gerçekleşme oranı arasındaki ortalama fark (olasılık güvenilirliği)
  * güven bantları: seçilen seçeneğin olasılığına göre başarı
  * haftalık blok bootstrap %90 güven aralığı (başarı % ve log loss farkı)
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

import numpy as np

from .markets import from_joint
from .metrics import EPS
from .model import joint, known_before

# kategori → (Türkçe ad, seçenek adları, maç sonucundan sınıf, olasılık vektörü)
LAB3 = ["1", "X", "2"]


def _res(a, b):
    return 0 if a > b else (1 if a == b else 2)


def _ou(line):
    return (lambda hg, ag, hh, ha: 0 if hg + ag > line else 1,
            lambda mk: [mk["ou"][str(line)]["over"], mk["ou"][str(line)]["under"]])


CATS = {
    "1x2": ("Maç sonucu (1X2)", LAB3, lambda hg, ag, hh, ha: _res(hg, ag),
            lambda mk: [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]]),
    "dc": ("Çifte şans", ["1X", "12", "X2"], None, None),  # özel (seçenekler örtüşür)
    "ou15": ("1,5 Alt/Üst", ["Üst", "Alt"], *_ou(1.5)),
    "ou25": ("2,5 Alt/Üst", ["Üst", "Alt"], *_ou(2.5)),
    "ou35": ("3,5 Alt/Üst", ["Üst", "Alt"], *_ou(3.5)),
    "btts": ("Karşılıklı gol", ["Var", "Yok"], lambda hg, ag, hh, ha: 0 if hg > 0 and ag > 0 else 1,
             lambda mk: [mk["btts"]["yes"], mk["btts"]["no"]]),
    "home05": ("Ev sahibi gol atar", ["Evet", "Hayır"], lambda hg, ag, hh, ha: 0 if hg > 0 else 1,
               lambda mk: [mk["team_goals"]["H"]["0.5"], 1 - mk["team_goals"]["H"]["0.5"]]),
    "away05": ("Deplasman gol atar", ["Evet", "Hayır"], lambda hg, ag, hh, ha: 0 if ag > 0 else 1,
               lambda mk: [mk["team_goals"]["A"]["0.5"], 1 - mk["team_goals"]["A"]["0.5"]]),
    "ah": ("Handikap (ev −1,5)", ["Ev kazanır", "Kazanamaz"], lambda hg, ag, hh, ha: 0 if hg - ag > 1.5 else 1,
           lambda mk: [mk["handicap"]["ah"]["-1.5"], 1 - mk["handicap"]["ah"]["-1.5"]]),
    "score": ("Doğru skor", None, None, None),  # özel (çok sınıflı, en olası skor)
    "ht1x2": ("İlk yarı sonucu", LAB3, lambda hg, ag, hh, ha: _res(hh, ha),
              lambda mk: [mk["ht_1x2"]["H"], mk["ht_1x2"]["D"], mk["ht_1x2"]["A"]]),
    "ht05": ("İlk yarı 0,5 Alt/Üst", ["Üst", "Alt"], lambda hg, ag, hh, ha: 0 if hh + ha > 0.5 else 1,
             lambda mk: [mk["ht_ou"]["0.5"], 1 - mk["ht_ou"]["0.5"]]),
    "htft": ("İlk yarı / maç sonucu", [f"{a}/{b}" for a in LAB3 for b in LAB3],
             lambda hg, ag, hh, ha: 3 * _res(hh, ha) + _res(hg, ag),
             lambda mk: [mk["htft"][f"{a}/{b}"] for a in LAB3 for b in LAB3]),
}
NEEDS_HT = {"ht1x2", "ht05", "htft"}
ORDER = ["1x2", "dc", "ou15", "ou25", "ou35", "btts", "home05", "away05", "ah", "score", "ht1x2", "ht05", "htft"]


def _markets(r, cache=None):
    J = joint(r["lh"], r["la"], r["half"], r.get("rho") or 0.0)
    return from_joint(J), J["ft"]


def _probs_outcome(cat, mk, ft, hg, ag, hh, ha):
    """(olasılık vektörü, gerçekleşen sınıf) ya da çifte şans/doğru skor için özel biçim."""
    if cat == "dc":
        p = [mk["dc"]["1X"], mk["dc"]["12"], mk["dc"]["X2"]]
        res = _res(hg, ag)
        hit = [res in (0, 1), res in (0, 2), res in (1, 2)]
        return p, hit
    if cat == "score":
        return ft, (hg, ag)
    _, _, f_out, f_p = CATS[cat]
    return f_p(mk), f_out(hg, ag, hh, ha)


def baseline_freqs(matches, start: date, days: int = 730) -> dict:
    """Bilgisiz temel: sınav başlangıcından önceki maçlarda her kategorinin seçenek frekansları."""
    rows = [m for m in matches if not m.get("awarded") and known_before(m, start)
            and (start - date.fromisoformat(m["date"])).days <= days]
    out = {}
    for cat in ORDER:
        if cat in ("dc", "score"):
            continue
        k = len(CATS[cat][1])
        c = np.full(k, 0.5)
        for m in rows:
            if cat in NEEDS_HT and m.get("hthg") is None:
                continue
            c[CATS[cat][2](m["hg"], m["ag"], m.get("hthg"), m.get("htag"))] += 1
        out[cat] = c / c.sum()
    sc = np.full((11, 11), 0.5)
    res = np.full(3, 0.5)
    for m in rows:
        if m["hg"] <= 10 and m["ag"] <= 10:
            sc[m["hg"], m["ag"]] += 1
        res[_res(m["hg"], m["ag"])] += 1
    out["score"] = sc / sc.sum()
    r = res / res.sum()
    out["dc"] = np.array([r[0] + r[1], r[0] + r[2], r[1] + r[2]])
    return out


def _week(d: str) -> str:
    x = date.fromisoformat(d)
    return x.isocalendar()[:2].__repr__()


def scorecard(recs: list[dict], matches: list[dict] | None = None, start: str | None = None,
              n_boot: int = 500, seed: int = 7) -> dict:
    """recs: lh, la, half, rho, hg, ag, hthg, htag, date alanlı sınav kayıtları."""
    recs = [r for r in recs if r.get("half") and r.get("lh") is not None]
    if not recs:
        return {"n": 0, "categories": {}}
    base = baseline_freqs(matches, date.fromisoformat(start)) if matches and start else None
    per = defaultdict(lambda: {"p": [], "hit": [], "ll": [], "br": [], "bll": [], "wk": []})
    for r in recs:
        mk, ft = _markets(r)
        hg, ag, hh, ha = r["hg"], r["ag"], r.get("hthg"), r.get("htag")
        wk = _week(r["date"])
        for cat in ORDER:
            if cat in NEEDS_HT and hh is None:
                continue
            p, y = _probs_outcome(cat, mk, ft, hg, ag, hh, ha)
            d = per[cat]
            if cat == "dc":
                j = int(np.argmax(p))
                d["p"].append(p[j]); d["hit"].append(bool(y[j]))
                ll = -np.log(max(EPS, p[j] if y[j] else 1 - p[j]))
                d["ll"].append(ll); d["br"].append((p[j] - y[j]) ** 2)
                if base is not None:
                    q = base["dc"][j]
                    d["bll"].append(-np.log(max(EPS, q if y[j] else 1 - q)))
            elif cat == "score":
                ftc = ft[:11, :11]
                i, j = np.unravel_index(int(np.argmax(ftc)), ftc.shape)
                d["p"].append(float(ftc[i, j])); d["hit"].append((i, j) == (hg, ag))
                pt = float(ft[hg, ag]) if hg < ft.shape[0] and ag < ft.shape[1] else EPS
                d["ll"].append(-np.log(max(EPS, pt)))
                if base is not None:
                    d["bll"].append(-np.log(base["score"][hg, ag] if hg <= 10 and ag <= 10 else EPS))
            else:
                p = np.asarray(p, float)
                j = int(np.argmax(p))
                d["p"].append(float(p[j])); d["hit"].append(j == y)
                d["ll"].append(-np.log(max(EPS, p[y])))
                oh = np.zeros(len(p)); oh[y] = 1
                d["br"].append(float(np.sum((p - oh) ** 2)))
                if base is not None:
                    d["bll"].append(-np.log(max(EPS, base[cat][y])))
            d["wk"].append(wk)
    rng = np.random.default_rng(seed)
    out = {}
    for cat in ORDER:
        d = per.get(cat)
        if not d or not d["hit"]:
            continue
        p, hit, ll = np.array(d["p"]), np.array(d["hit"], float), np.array(d["ll"])
        n, c = len(hit), int(hit.sum())
        row = {"name": CATS[cat][0], "n": n, "correct": c, "wrong": n - c, "accuracy": round(c / n, 4),
               "avg_conf": round(float(p.mean()), 4), "logloss": round(float(ll.mean()), 4),
               "ece": round(_ece(p, hit), 4), "bands": _bands(p, hit)}
        if d["br"]:
            row["brier"] = round(float(np.mean(d["br"])), 4)
        if d["bll"]:
            bll = np.array(d["bll"])
            row["base_logloss"] = round(float(bll.mean()), 4)
            row["beats_base"] = bool(ll.mean() < bll.mean())
        # haftalık blok bootstrap
        wks = np.array(d["wk"])
        uw = np.unique(wks)
        if len(uw) >= 8 and n_boot:
            idx = {w: np.where(wks == w)[0] for w in uw}
            accs, dll = [], []
            for _ in range(n_boot):
                sel = np.concatenate([idx[w] for w in rng.choice(uw, len(uw))])
                accs.append(hit[sel].mean())
                if d["bll"]:
                    dll.append(ll[sel].mean() - bll[sel].mean())
            row["accuracy_ci90"] = [round(float(np.quantile(accs, 0.05)), 4), round(float(np.quantile(accs, 0.95)), 4)]
            if dll:
                row["ll_diff_ci90"] = [round(float(np.quantile(dll, 0.05)), 4), round(float(np.quantile(dll, 0.95)), 4)]
        out[cat] = row
    return {"n": len(recs), "categories": out}


def _ece(p, hit, bins=10):
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for i in range(bins):
        s = (p >= edges[i]) & ((p < edges[i + 1]) if i < bins - 1 else (p <= 1))
        if s.any():
            e += s.mean() * abs(p[s].mean() - hit[s].mean())
    return float(e)


def _bands(p, hit):
    out = []
    for lo, hi in ((0.0, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01)):
        s = (p >= lo) & (p < hi)
        if s.sum():
            out.append({"band": f"%{int(lo * 100)}–{min(100, int(hi * 100))}", "n": int(s.sum()),
                        "pred": round(float(p[s].mean()), 4), "obs": round(float(hit[s].mean()), 4)})
    return out


def merge(cards: list[dict]) -> dict:
    """Lig karnelerini birleştir (n ağırlıklı)."""
    acc = defaultdict(lambda: {"n": 0, "correct": 0, "ll": 0.0, "bll": 0.0, "bn": 0, "ece": 0.0, "name": ""})
    for c in cards:
        for cat, r in (c or {}).get("categories", {}).items():
            a = acc[cat]
            a["name"] = r["name"]; a["n"] += r["n"]; a["correct"] += r["correct"]
            a["ll"] += r["logloss"] * r["n"]; a["ece"] += r["ece"] * r["n"]
            if "base_logloss" in r:
                a["bll"] += r["base_logloss"] * r["n"]; a["bn"] += r["n"]
    out = {}
    for cat in ORDER:
        if cat not in acc or not acc[cat]["n"]:
            continue
        a = acc[cat]
        out[cat] = {"name": a["name"], "n": a["n"], "correct": a["correct"], "wrong": a["n"] - a["correct"],
                    "accuracy": round(a["correct"] / a["n"], 4), "logloss": round(a["ll"] / a["n"], 4),
                    "ece": round(a["ece"] / a["n"], 4)}
        if a["bn"]:
            out[cat]["base_logloss"] = round(a["bll"] / a["bn"], 4)
            out[cat]["beats_base"] = out[cat]["logloss"] < out[cat]["base_logloss"]
    return out


# ---------------------------------------------------------------- ileriye dönük (canlı kayıt) değerlendirme

PROSPECTIVE = [("p1x2", "Maç sonucu (1X2)", lambda m: _res(m["hg"], m["ag"]), 3),
               ("ou15", "1,5 Alt/Üst", lambda m: 0 if m["hg"] + m["ag"] > 1.5 else 1, 2),
               ("ou25", "2,5 Alt/Üst", lambda m: 0 if m["hg"] + m["ag"] > 2.5 else 1, 2),
               ("ou35", "3,5 Alt/Üst", lambda m: 0 if m["hg"] + m["ag"] > 3.5 else 1, 2),
               ("btts", "Karşılıklı gol", lambda m: 0 if m["hg"] > 0 and m["ag"] > 0 else 1, 2),
               ("ht1x2", "İlk yarı sonucu", lambda m: _res(m["hthg"], m["htag"]) if m.get("hthg") is not None else None, 3)]


def prospective_summary(rows: list[dict], matches: list[dict]) -> dict:
    """Maç başına başlama anından önceki EN SON kayıtlı tahmin, gerçekleşen sonuçla karşılaştırılır."""
    res = {m["id"]: m for m in matches if m["hg"] is not None and not m.get("awarded")}
    last = {}
    for r in rows:
        guard = r.get("log_guard_utc") or r["kickoff_utc"]
        if r["logged_at"] < guard and (r["id"] not in last or r["logged_at"] > last[r["id"]]["logged_at"]):
            last[r["id"]] = r
    done = [(r, res[i]) for i, r in last.items() if i in res]
    out = {"logged": len(rows), "matches_with_prediction": len(last), "resolved": len(done),
           "first_logged_at": min((r["logged_at"] for r in rows), default=None), "categories": {}}
    for key, name, f_y, k in PROSPECTIVE:
        P, Y = [], []
        for r, m in done:
            if key not in r or r[key] is None:
                continue
            y = f_y(m)
            if y is None:
                continue
            p = r[key] if isinstance(r[key], list) else [r[key], 1 - r[key]]
            P.append(p); Y.append(y)
        if not P:
            continue
        P, Y = np.array(P, float), np.array(Y)
        hit = P.argmax(1) == Y
        out["categories"][key] = {"name": name, "n": len(Y), "correct": int(hit.sum()), "wrong": int((~hit).sum()),
                                  "accuracy": round(float(hit.mean()), 4),
                                  "logloss": round(float(np.mean(-np.log(np.clip(P[np.arange(len(Y)), Y], EPS, 1)))), 4)}
    if "p1x2" in out["categories"]:  # geriye uyumluluk
        out["1x2_logloss"] = out["categories"]["p1x2"]["logloss"]
        out["1x2_accuracy"] = out["categories"]["p1x2"]["accuracy"]
    if done:
        out["recent"] = [{"home": r["home"], "away": r["away"], "p": r["p1x2"], "score": f"{m['hg']}-{m['ag']}",
                          "logged_at": r["logged_at"]} for r, m in sorted(done, key=lambda x: x[1]["date"])[-20:]]
    return out
