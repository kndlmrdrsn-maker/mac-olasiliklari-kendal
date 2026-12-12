"""Korner, kart, penaltı ve duran top modeli.

Kaynak: 11footy (github.com/fm-devlab/11footy-dataset), CC BY-NC 4.0 — maç başına takım istatistikleri
(korner, sarı/kırmızı kart, penaltı) ve şutlar (durum: korner/duran top/serbest vuruş, xG). Ticari olmayan
kullanım, kaynak gösterilerek. Ham veri depoya ve siteye konmaz; yalnızca türetilmiş olasılıklar yayımlanır.

Model (her yarışma ayrı): takımın lehine ve aleyhine istatistiği, saha ortalamasına oranla, zamanla azalan
ağırlıkla ve lig ortalamasına büzülerek tahmin edilir: E[ev] = μ_ev · atak_ev · savunma_dep.
Sayılar negatif binom (aşırı yayılım lig verisinden), seyrek olaylar (kırmızı kart, penaltı, duran top golü)
Poisson. Sınav: aylık yeniden kurulan ileri yürüyen sınav; her kategori lig ortalamasına (frekans) karşı
log loss ile ölçülür ve yalnızca sınavı geçen kategori yayımlanır.
"""
from __future__ import annotations

import csv
import io
import json
import math
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher

import numpy as np

from .config import RAW_DIR, USER_AGENT
from .teams import canon

API = "https://api.github.com/repos/fm-devlab/11footy-dataset/releases/latest"
DL = "https://github.com/fm-devlab/11footy-dataset/releases/download/{tag}/{asset}"
DIR = RAW_DIR / "11footy"
SOURCE = {"source": "11footy", "url": "https://github.com/fm-devlab/11footy-dataset", "license": "CC BY-NC 4.0"}

# yarışma -> 11footy dosyası
ASSETS = {
    "en1": "england.premier-league", "es1": "spain.la-liga", "it1": "italy.serie-a", "de1": "germany.bundesliga",
    "fr1": "france.ligue-1", "ucl": "european-cups.champions-league", "uel": "european-cups.europa-league",
    "uecl": "european-cups.conference-league",
}
UEFA = ("ucl", "uel", "uecl")
XI = 0.004            # günlük ağırlık azalması (yarı ömür ~170 gün)
WINDOW = 730          # eğitim penceresi (gün)
SHRINK = {"cor": 8.0, "yel": 8.0, "red": 60.0, "pen": 40.0, "spxg": 15.0, "box": 8.0}  # lig ortalamasına büzme (sanal maç)
SP = ("corner", "set_piece", "direct_free_kick")
BOX = ("penalty_area", "six_yard_box")
CORNER_LINES = (8.5, 9.5, 10.5, 11.5)
CARD_LINES = (3.5, 4.5, 5.5)
TEST_START = "2025-07-01"
# sınav kategorileri: ad, tür
CATS = {
    "corners_ou95": "Korner 9,5 alt/üst",
    "corners_more": "Daha çok korner (ev / eşit / deplasman)",
    "cards_ou45": "Sarı kart 4,5 alt/üst",
    "red": "Kırmızı kart var/yok",
    "pen": "Penaltı var/yok",
    "sp_goal": "Duran toptan gol var/yok",
}


# ---------------------------------------------------------------- veri

def _latest_tag(offline: bool) -> str | None:
    meta = DIR / "meta.json"
    old = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    if offline:
        return old.get("tag")
    fresh = old.get("checked_at", "") >= (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat()
    if fresh and old.get("tag"):
        return old["tag"]
    try:
        req = urllib.request.Request(API, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            tag = json.load(r)["tag_name"]
    except Exception:
        return old.get("tag")  # kesinti: son indirilen sürüm kullanılır
    DIR.mkdir(parents=True, exist_ok=True)
    meta.write_text(json.dumps({"tag": tag, "checked_at": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    return tag


def _zip(asset: str, tag: str, offline: bool):
    p = DIR / f"{asset}.{tag}.csv.zip"
    if not p.exists() and not offline:
        req = urllib.request.Request(DL.format(tag=tag, asset=asset + ".csv.zip"), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
        for old in DIR.glob(f"{asset}.*.csv.zip"):
            old.unlink()
        p.write_bytes(data)
    return zipfile.ZipFile(p) if p.exists() else None


def _rows(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"))


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(comp: str, offline: bool = False) -> tuple[list[dict], dict, dict]:
    """Oynanmış maçlar (tarih, takımlar, istatistikler), takım adları, kaynak bilgisi."""
    tag = _latest_tag(offline)
    if not tag:
        raise RuntimeError("11footy sürümü alınamadı")
    z = _zip(ASSETS[comp], tag, offline)
    if z is None:
        raise RuntimeError("11footy dosyası yok")
    names = {r["team_id"]: r["name"] for r in _rows(z, "teams.csv")}
    ms = {}
    for r in _rows(z, "matches.csv"):
        if r["status"] != "played" or not r["kickoff_utc"]:
            continue
        ms[r["match_id"]] = {"id": r["match_id"], "date": r["local_date"] or r["kickoff_utc"][:10],
                             "h": r["home_team_id"], "a": r["away_team_id"],
                             "neutral": r.get("neutral_venue") == "1", "st": {}}
    for r in _rows(z, "match_team_statistics.csv"):
        m = ms.get(r["match_id"])
        if m is None or r["layer"] != "report" and r["team_id"] in m["st"]:
            continue
        side = "h" if r["team_id"] == m["h"] else "a" if r["team_id"] == m["a"] else None
        if side:
            m["st"][side] = {"cor": _num(r["corners"]), "yel": _num(r["yellow_cards"]), "red": _num(r["red_cards"]),
                             "pen": _num(r["penalties_taken"]), "sh": _num(r["shots"]), "sot": _num(r["shots_on_target"]),
                             "poss": _num(r["possession_percent"])}
    spx = defaultdict(lambda: {"h": 0.0, "a": 0.0, "gh": 0, "ga": 0, "ph": 0, "pa": 0, "bh": 0, "ba": 0,
                               "tracked": False, "any": False})
    for r in _rows(z, "shots.csv"):
        m = ms.get(r["match_id"])
        if m is None:
            continue
        side = "h" if r["team_id"] == m["h"] else "a" if r["team_id"] == m["a"] else None
        if not side:
            continue
        e = spx[r["match_id"]]
        e["any"] = True
        x = _num(r.get("xg"))
        if x is not None:
            e["x" + side] = e.get("x" + side, 0.0) + x
        if r["situation"] == "penalty":
            e["p" + side] += 1
        elif r.get("zone") in BOX:
            e["b" + side] += 1  # ceza sahası içinden penaltı dışı şut: penaltı kazanma eğiliminin bol örnekli göstergesi
        if r["situation"] in SP:
            xg = _num(r.get("xg"))
            if xg is not None:
                e[side] += xg
                e["tracked"] = True
            if r["result"] == "goal":
                e["g" + side] += 1
    out = []
    for mid, m in ms.items():
        if "h" not in m["st"] or "a" not in m["st"]:
            continue
        h, a = m["st"]["h"], m["st"]["a"]
        e = spx.get(mid)
        out.append({"id": mid, "date": m["date"], "home": m["h"], "away": m["a"], "neutral": m["neutral"],
                    "cor": (h["cor"], a["cor"]), "yel": (h["yel"], a["yel"]), "red": (h["red"], a["red"]),
                    # penaltı: şut kaydı varsa penaltı şutu sayısı, yoksa takım istatistiği
                    "pen": (e["ph"], e["pa"]) if e and e["any"] else (h["pen"], a["pen"]),
                    "spxg": (e["h"], e["a"]) if e and e["tracked"] else (None, None),
                    "spg": (e["gh"], e["ga"]) if e else (None, None),
                    "box": (e["bh"], e["ba"]) if e and e["any"] else (None, None),
                    "xg": (e.get("xh", 0.0), e.get("xa", 0.0)) if e and ("xh" in e or "xa" in e) else (None, None),
                    "sh": (h["sh"], a["sh"]), "sot": (h["sot"], a["sot"]), "poss": (h["poss"], a["poss"])})
    out.sort(key=lambda r: (r["date"], r["id"]))
    src = SOURCE | {"release": tag, "file": ASSETS[comp] + ".csv.zip",
                    "last_match": out[-1]["date"] if out else None, "matches": len(out)}
    return out, names, src


# ---------------------------------------------------------------- model

class Rates:
    """Bir istatistik için saha ortalamaları ve takım atak/savunma çarpanları."""

    def __init__(self, rows, key, cutoff: str):
        k0 = SHRINK[key]
        lo = (date.fromisoformat(cutoff) - timedelta(days=WINDOW)).isoformat()
        use = [r for r in rows if lo <= r["date"] < cutoff and r[key][0] is not None and r[key][1] is not None]
        self.n = len(use)
        if not use:
            self.mu = (None, None)
            return
        cd = date.fromisoformat(cutoff)
        w = np.array([math.exp(-XI * (cd - date.fromisoformat(r["date"])).days) for r in use])
        xh = np.array([r[key][0] for r in use], float)
        xa = np.array([r[key][1] for r in use], float)
        self.mu = (float((w * xh).sum() / w.sum()), float((w * xa).sum() / w.sum()))
        mh, ma = max(self.mu[0], 1e-6), max(self.mu[1], 1e-6)
        att, dfn, wt = defaultdict(float), defaultdict(float), defaultdict(float)
        for r, wi, a_, b_ in zip(use, w, xh, xa):
            att[r["home"]] += wi * a_ / mh
            dfn[r["away"]] += wi * a_ / mh
            att[r["away"]] += wi * b_ / ma
            dfn[r["home"]] += wi * b_ / ma
            wt[r["home"]] += wi
            wt[r["away"]] += wi
        self.att = {t: (att[t] + k0) / (wt[t] + k0) for t in wt}
        self.dfn = {t: (dfn[t] + k0) / (wt[t] + k0) for t in wt}
        self.wt = dict(wt)
        # aşırı yayılım (negatif binom): Var = m + m²/k ; momentler yöntemi
        mh_ = np.array([self.mu[0] * self.att.get(r["home"], 1) * self.dfn.get(r["away"], 1) for r in use])
        ma_ = np.array([self.mu[1] * self.att.get(r["away"], 1) * self.dfn.get(r["home"], 1) for r in use])
        m_ = np.concatenate([mh_, ma_])
        x_ = np.concatenate([xh, xa])
        excess = float(((x_ - m_) ** 2 - m_).mean())
        self.k = float(np.clip((m_ ** 2).mean() / excess, 2.0, 500.0)) if excess > 1e-6 else 500.0

    def expect(self, h, a):
        if self.mu[0] is None:
            return None
        return (self.mu[0] * self.att.get(h, 1.0) * self.dfn.get(a, 1.0),
                self.mu[1] * self.att.get(a, 1.0) * self.dfn.get(h, 1.0))

    def known(self, t) -> float:
        return self.wt.get(t, 0.0) if self.mu[0] is not None else 0.0


def nb_pmf(m: float, k: float, n: int = 40) -> np.ndarray:
    p = k / (k + m)
    out = np.empty(n)
    out[0] = p ** k
    for i in range(1, n):
        out[i] = out[i - 1] * (i - 1 + k) / i * (1 - p)
    return out / out.sum()


def _ou(pmf: np.ndarray, line: float) -> float:
    return float(pmf[: int(math.floor(line)) + 1].sum())  # alt olasılığı


class EventModel:
    def __init__(self, rows, cutoff: str):
        self.cutoff = cutoff
        self.r = {k: Rates(rows, k, cutoff) for k in ("cor", "yel", "red", "pen", "spxg", "box")}
        self.sp_ratio = self._sp_ratio(rows)
        self.any = self._any_rates(rows)

    def _any_rates(self, rows):
        """Seyrek olaylar: son 2 yılda olayın en az bir kez görüldüğü maç oranı (ağırlıksız) → Poisson yoğunluğu.
        Ağırlıklı ortalama sayıdan (tekrarlanan penaltı, çift kırmızı) daha kararlı; takım farkı bunun üstüne eklenir."""
        lo = (date.fromisoformat(self.cutoff) - timedelta(days=WINDOW)).isoformat()
        out = {}
        for k in ("red", "pen", "spg"):
            u = [sum(r[k]) > 0 for r in rows if lo <= r["date"] < self.cutoff and r[k][0] is not None
                 and (k != "spg" or r["spxg"][0] is not None)]
            if len(u) >= 200 and 0 < np.mean(u) < 1:
                out[k] = -math.log(1 - float(np.mean(u)))
        return out

    def _rare(self, k, base: Rates, proxy: Rates, h, a):
        """Lig yoğunluğu × takım eğilimi. Eğilim bol örnekli bir göstergeden alınır (kırmızı ← sarı kart,
        penaltı ← ceza sahası şutu, duran top golü ← duran top xG'si) ve karekökle sönümlenir (sınavda en iyisi)."""
        if k not in self.any or base.mu[0] is None or proxy.mu[0] is None:
            return None
        mh = (proxy.att.get(h, 1.0) * proxy.dfn.get(a, 1.0)) ** 0.5
        ma = (proxy.att.get(a, 1.0) * proxy.dfn.get(h, 1.0)) ** 0.5
        wh = base.mu[0] / max(base.mu[0] + base.mu[1], 1e-9)
        return round(1 - math.exp(-self.any[k] * (wh * mh + (1 - wh) * ma)), 4)

    def _sp_ratio(self, rows):
        """Duran top xG'sinin gerçekleşen duran top golüne oranı (kalibrasyon)."""
        lo = (date.fromisoformat(self.cutoff) - timedelta(days=WINDOW)).isoformat()
        u = [r for r in rows if lo <= r["date"] < self.cutoff and r["spxg"][0] is not None]
        xg = sum(r["spxg"][0] + r["spxg"][1] for r in u)
        g = sum(r["spg"][0] + r["spg"][1] for r in u)
        return g / xg if xg > 0 and len(u) >= 100 else None

    def predict(self, h, a) -> dict | None:
        rc = self.r["cor"]
        if rc.n < 200 or min(rc.known(h), rc.known(a)) < 3:
            return None
        out = {}
        ch, ca = rc.expect(h, a)
        ph, pa = nb_pmf(ch, rc.k), nb_pmf(ca, rc.k)
        tot = np.convolve(ph, pa)[:40]
        tot /= tot.sum()
        diff = np.subtract.outer(np.arange(40), np.arange(40))
        joint_ = np.outer(ph, pa)
        out["corners"] = {"exp": [round(ch, 2), round(ca, 2)], "pmf": [round(float(x), 4) for x in tot[:25]],
                          "ou": {str(l): {"under": round(_ou(tot, l), 4), "over": round(1 - _ou(tot, l), 4)} for l in CORNER_LINES},
                          "team_ou": {s: {str(l): round(1 - _ou(p, l), 4) for l in (3.5, 4.5, 5.5)} for s, p in (("h", ph), ("a", pa))},
                          "more": {"H": round(float(joint_[diff > 0].sum()), 4), "D": round(float(joint_[diff == 0].sum()), 4),
                                   "A": round(float(joint_[diff < 0].sum()), 4)}}
        ry = self.r["yel"]
        if ry.n >= 200:
            yh, ya = ry.expect(h, a)
            ty = np.convolve(nb_pmf(yh, ry.k), nb_pmf(ya, ry.k))[:40]
            ty /= ty.sum()
            out["cards"] = {"exp": [round(yh, 2), round(ya, 2)],
                            "ou": {str(l): {"under": round(_ou(ty, l), 4), "over": round(1 - _ou(ty, l), 4)} for l in CARD_LINES}}
        if self.r["red"].n >= 200 and ry.n >= 200:
            x = self._rare("red", self.r["red"], ry, h, a)
            if x is not None:
                out["red"] = x
        if self.r["pen"].n >= 200 and self.r["box"].n >= 200:
            x = self._rare("pen", self.r["pen"], self.r["box"], h, a)
            if x is not None:
                out["pen"] = x
        rs = self.r["spxg"]
        if rs.n >= 200 and self.sp_ratio:
            sh, sa = rs.expect(h, a)
            x = self._rare("spg", rs, rs, h, a)
            if x is not None:
                out["sp"] = {"exp": [round(sh * self.sp_ratio, 3), round(sa * self.sp_ratio, 3)], "goal": x}
        return out


# ---------------------------------------------------------------- sınav

def _bin_ll(p, y):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if y else 1 - p)


def _cat_prob(pr: dict, cat: str):
    """Kategori için modelin olasılık vektörü (ikili: [evet]) ve olay sınıfı."""
    if cat == "corners_ou95" and "corners" in pr:
        return pr["corners"]["ou"]["9.5"]["over"]
    if cat == "corners_more" and "corners" in pr:
        c = pr["corners"]["more"]
        return [c["H"], c["D"], c["A"]]
    if cat == "cards_ou45" and "cards" in pr:
        return pr["cards"]["ou"]["4.5"]["over"]
    if cat == "red" and "red" in pr:
        return pr["red"]
    if cat == "pen" and "pen" in pr:
        return pr["pen"]
    if cat == "sp_goal" and "sp" in pr:
        return pr["sp"]["goal"]
    return None


def _outcome(r: dict, cat: str):
    def ok(k):
        return r[k][0] is not None and r[k][1] is not None
    if cat == "corners_ou95":
        return (sum(r["cor"]) > 9.5) if ok("cor") else None
    if cat == "corners_more":
        return (0 if r["cor"][0] > r["cor"][1] else 1 if r["cor"][0] == r["cor"][1] else 2) if ok("cor") else None
    if cat == "cards_ou45":
        return (sum(r["yel"]) > 4.5) if ok("yel") else None
    if cat == "red":
        return (sum(r["red"]) > 0) if ok("red") else None
    if cat == "pen":
        return (sum(r["pen"]) > 0) if ok("pen") else None
    if cat == "sp_goal":
        return (sum(r["spg"]) > 0) if r["spxg"][0] is not None else None
    return None


def backtest(rows: list[dict], start: str = TEST_START) -> tuple[dict, list]:
    """İleri yürüyen sınav: her ayın başında yalnızca o tarihten önceki maçlarla yeniden kurulur."""
    test = [r for r in rows if r["date"] >= start]
    cache, recs = {}, []
    for r in test:
        cut = r["date"][:8] + "01"
        if cut not in cache:
            cache[cut] = EventModel(rows, cut)
        em = cache[cut]
        pr = em.predict(r["home"], r["away"])
        if pr is None:
            continue
        train_max = max((x["date"] for x in rows if x["date"] < cut), default=None)
        recs.append({"id": r["id"], "date": r["date"], "cutoff": cut, "train_max": train_max, "pr": pr, "r": r})
    return summarize(rows, recs, start), recs


def summarize(rows, recs, start) -> dict:
    past = [r for r in rows if r["date"] < start and r["date"] >= (date.fromisoformat(start) - timedelta(days=730)).isoformat()]
    cats = {}
    for cat, name in CATS.items():
        ys = [(_cat_prob(x["pr"], cat), _outcome(x["r"], cat)) for x in recs]
        ys = [(p, y) for p, y in ys if p is not None and y is not None]
        if len(ys) < 50:
            continue
        base_y = [_outcome(r, cat) for r in past]
        base_y = [y for y in base_y if y is not None]
        if len(base_y) < 50:
            continue
        if cat == "corners_more":
            f = np.bincount(np.array(base_y, int), minlength=3) / len(base_y)
            ll = float(np.mean([-math.log(max(p[y], 1e-6)) for p, y in ys]))
            bl = float(np.mean([-math.log(max(f[y], 1e-6)) for _, y in ys]))
            corr = sum(int(np.argmax(p)) == y for p, y in ys)
            conf = float(np.mean([max(p) for p, _ in ys]))
            ece = _ece([(max(p), int(np.argmax(p)) == y) for p, y in ys])
        else:
            f = float(np.mean(base_y))
            ll = float(np.mean([_bin_ll(p, y) for p, y in ys]))
            bl = float(np.mean([_bin_ll(f, y) for _, y in ys]))
            corr = sum((p >= 0.5) == bool(y) for p, y in ys)
            conf = float(np.mean([max(p, 1 - p) for p, _ in ys]))
            ece = _ece([(p, bool(y)) for p, y in ys])
        n = len(ys)
        cats[cat] = {"name": name, "n": n, "correct": int(corr), "wrong": int(n - corr), "accuracy": round(corr / n, 4),
                     "avg_conf": round(conf, 4), "logloss": round(ll, 4), "base_logloss": round(bl, 4),
                     "ece": round(ece, 4), "pass": ll < bl}
    leak = all(x["train_max"] is None or x["train_max"] < x["date"] for x in recs)
    return {"range": [start, "bugün"], "n": len(recs), "categories": cats,
            "leakage_check": {"max_train_date_lt_match_date": leak, "n": len(recs)}}


def _ece(pairs, bins=10):
    if not pairs:
        return 0.0
    b = defaultdict(list)
    for p, y in pairs:
        b[min(int(p * bins), bins - 1)].append((p, y))
    return sum(len(v) / len(pairs) * abs(np.mean([p for p, _ in v]) - np.mean([y for _, y in v])) for v in b.values())


# ---------------------------------------------------------------- takım eşleme

def _norm(s: str) -> str:
    return canon(s or "")


def team_mapper(names: dict, rows: list[dict], since: str):
    """Fikstürdeki takım adını 11footy takım kimliğine bağlar (son iki sezonda oynayan takımlar arasında)."""
    recent = {t for r in rows if r["date"] >= since for t in (r["home"], r["away"])}
    cand = {tid: _norm(names.get(tid, "")) for tid in recent}

    def find(name: str):
        k = _norm(name)
        exact = [t for t, c in cand.items() if c == k]
        if len(exact) == 1:
            return exact[0]
        tok = set(k.split())
        sub = [t for t, c in cand.items() if tok and (tok <= set(c.split()) or set(c.split()) <= tok)]
        if len(sub) == 1:
            return sub[0]
        best = sorted(((SequenceMatcher(None, k, c).ratio(), t) for t, c in cand.items()), reverse=True)[:2]
        if best and best[0][0] >= 0.82 and (len(best) == 1 or best[0][0] - best[1][0] >= 0.08):
            return best[0][1]
        return None
    return find


def build(comp: str, today: date, offline: bool) -> dict:
    """Yarışma için model, sınav, son 365 günün ortalamaları ve takım eşleyici."""
    rows, names, src = load(comp, offline)
    summary, recs = backtest(rows)
    em = EventModel(rows, today.isoformat())
    find = team_mapper(names, rows, (today - timedelta(days=500)).isoformat())
    last = [r for r in rows if r["date"] >= (today - timedelta(days=365)).isoformat()]
    base = {}
    for cat in ("corners_ou95", "cards_ou45", "red", "pen", "sp_goal"):
        ys = [y for y in (_outcome(r, cat) for r in last) if y is not None]
        if len(ys) >= 100:
            base[cat] = {"p": round(float(np.mean(ys)), 4), "n": len(ys)}
    summary["base_recent"] = base
    age = (today - date.fromisoformat(src["last_match"])).days if src["last_match"] else None
    try:
        squads = squad_profiles(comp, src["release"], offline)
    except Exception:  # oyuncu tablosu alınamazsa yalnızca takım istatistikleri gösterilir
        squads = {}
    return {"comp": comp, "model": em, "find": find, "summary": summary, "source": src, "data_age_days": age, "rows": rows,
            "squads": squads, "names": names}


def for_fixture(ev: dict, home: str, away: str) -> dict | None:
    """Maç için korner/kart/penaltı/duran top. Sınavı geçen kategori model olasılığıyla, geçemeyen
    kategori son 365 günün yarışma ortalamasıyla (açıkça işaretli) verilir; takım eşleşmezse None."""
    if ev is None:
        return None
    h, a = ev["find"](home), ev["find"](away)
    if not h or not a or h == a:
        return None
    pr = ev["model"].predict(h, a)
    if pr is None:
        return None
    cats = ev["summary"]["categories"]
    ok = {c for c, v in cats.items() if v["pass"]}
    base = ev["summary"].get("base_recent", {})
    out = {"data_until": ev["source"]["last_match"], "source": "11footy (CC BY-NC 4.0)", "ref": [ev["comp"], h, a]}
    if {"corners_ou95", "corners_more"} & ok:
        out["corners"] = dict(pr["corners"], tested=sorted({"corners_ou95", "corners_more"} & ok))
    elif "corners_ou95" in base:
        out["corners_base"] = base["corners_ou95"]["p"]
    if "cards_ou45" in ok and "cards" in pr:
        out["cards"] = pr["cards"]
    elif "cards_ou45" in base:
        out["cards_base"] = base["cards_ou45"]["p"]
    for cat, key, val in (("red", "red", pr.get("red")), ("pen", "pen", pr.get("pen")),
                          ("sp_goal", "sp", (pr.get("sp") or {}).get("goal"))):
        if cat in ok and val is not None:
            out[key] = {"p": val, "model": True}
        elif cat in base:
            out[key] = {"p": base[cat]["p"], "model": False}
    if "sp" in out and out["sp"]["model"] and pr.get("sp"):
        out["sp"]["exp"] = pr["sp"]["exp"]
    return out


# ---------------------------------------------------------------- ileriye dönük (sonuçtan önce kaydedilen) olay tahminleri

def ledger_entry(evx: dict) -> dict | None:
    """Kayda yalnızca sınavı geçen (model) olasılıklar yazılır."""
    if not evx or "ref" not in evx:
        return None
    e = {"ref": evx["ref"]}
    if "corners" in evx:
        e["corners_ou95"] = evx["corners"]["ou"]["9.5"]["over"]
        e["corners_more"] = [evx["corners"]["more"][k] for k in "HDA"]
    if "cards" in evx:
        e["cards_ou45"] = evx["cards"]["ou"]["4.5"]["over"]
    for cat, key in (("red", "red"), ("pen", "pen"), ("sp_goal", "sp")):
        if (evx.get(key) or {}).get("model"):
            e[cat] = evx[key]["p"]
    return e if len(e) > 1 else None


def prospective(records: list[dict], evs: dict) -> dict:
    """Başlamadan önce kaydedilen son olay tahmini, 11footy'de sonuçlanan maçla (aynı takımlar, ±1 gün) karşılaştırılır."""
    idx = {}
    for comp, ev in evs.items():
        for r in ev.get("rows", []):
            idx.setdefault((comp, r["home"], r["away"]), []).append(r)
    last = {}
    for r in records:
        guard = r.get("log_guard_utc") or r.get("kickoff_utc")
        if r.get("ev") and guard and r["logged_at"] < guard and (r["id"] not in last or r["logged_at"] > last[r["id"]]["logged_at"]):
            last[r["id"]] = r
    acc = {}
    resolved = 0
    for rec in last.values():
        comp, h, a = rec["ev"]["ref"]
        when = rec.get("kickoff_utc") or rec.get("log_guard_utc")
        if not when:
            continue
        d = date.fromisoformat(when[:10])
        hit = [x for x in idx.get((comp, h, a), []) if abs((date.fromisoformat(x["date"]) - d).days) <= 1]
        if not hit:
            continue
        resolved += 1
        for cat in CATS:
            p, y = rec["ev"].get(cat), _outcome(hit[0], cat)
            if p is None or y is None:
                continue
            a_ = acc.setdefault(cat, {"name": CATS[cat], "n": 0, "correct": 0, "ll": 0.0})
            a_["n"] += 1
            if isinstance(p, list):
                a_["correct"] += int(int(np.argmax(p)) == y)
                a_["ll"] += -math.log(max(p[y], 1e-6))
            else:
                a_["correct"] += int((p >= 0.5) == bool(y))
                a_["ll"] += _bin_ll(p, y)
    cats = {c: {"name": v["name"], "n": v["n"], "correct": v["correct"], "wrong": v["n"] - v["correct"],
                "accuracy": round(v["correct"] / v["n"], 4), "logloss": round(v["ll"] / v["n"], 4)} for c, v in acc.items()}
    return {"matches_with_prediction": len(last), "resolved": resolved, "categories": cats}


# ---------------------------------------------------------------- takım ve oyuncu profili (yalnızca bilgi; modele girmez)

POS_ORDER = {"goalkeeper": 0, "defender": 1, "midfielder": 2, "forward": 3}
POS_TR = {"goalkeeper": "K", "defender": "D", "midfielder": "O", "forward": "F"}
_PLAYERS = {}


def _player_names(tag: str, offline: bool) -> dict:
    if tag not in _PLAYERS:
        z = _zip("players", tag, offline)
        _PLAYERS[tag] = {r["player_id"]: r.get("short_name") or r["name"] for r in _rows(z, "players.csv")} if z else {}
    return _PLAYERS[tag]


def squad_profiles(comp: str, tag: str, offline: bool) -> dict:
    """Takım başına: son 5 lig maçında en çok ilk 11'de başlayanlar ve son diziliş, sezonun golcüleri."""
    z = _zip(ASSETS[comp], tag, offline)
    names = _player_names(tag, offline)
    played = {r["match_id"]: r["local_date"] or r["kickoff_utc"][:10] for r in _rows(z, "matches.csv")
              if r["status"] == "played" and (r["local_date"] or r["kickoff_utc"])}
    starts = defaultdict(list)  # takım -> [(tarih, maç, oyuncu, mevki)]
    for r in _rows(z, "match_players.csv"):
        if r["started"] == "1" and r["match_id"] in played:
            starts[r["team_id"]].append((played[r["match_id"]], r["match_id"], r["player_id"], r["position_group"]))
    form = {}
    for r in _rows(z, "match_team_sheets.csv"):
        if r["match_id"] in played and r["formation"]:
            d = played[r["match_id"]]
            if r["team_id"] not in form or d > form[r["team_id"]][0]:
                form[r["team_id"]] = (d, r["formation"])
    season = max((r["season_id"] for r in _rows(z, "seasons.csv")), key=int)
    tot = defaultdict(list)
    for r in _rows(z, "player_season_totals.csv"):
        if r["season_id"] == season:
            tot[r["team_id"]].append(r)
    out = {}
    for t, xs in starts.items():
        last = sorted({(d, m) for d, m, _, _ in xs})[-5:]
        ids = {m for _, m in last}
        cnt, pos = defaultdict(int), {}
        for _, m, pl, pg in xs:
            if m in ids:
                cnt[pl] += 1
                pos[pl] = pg
        xi = sorted(cnt, key=lambda p: (-cnt[p], POS_ORDER.get(pos[p], 9)))[:11]
        xi.sort(key=lambda p: (POS_ORDER.get(pos[p], 9), -cnt[p]))
        sc = sorted(tot.get(t, []), key=lambda r: (-int(r["goals"] or 0), -int(r["assists"] or 0)))
        out[t] = {"xi": [[names.get(p, "?"), POS_TR.get(pos[p], ""), cnt[p]] for p in xi], "xi_matches": len(ids),
                  "formation": form.get(t, (None, None))[1],
                  "scorers": [[names.get(r["player_id"], "?"), int(r["goals"] or 0), int(r["assists"] or 0), int(r["appearances"] or 0)]
                              for r in sc[:4] if int(r["goals"] or 0) > 0]}
    return out


def _style(rows, t, n=10) -> dict | None:
    """Son n lig maçında maç başı xG, şut, isabetli şut, topa sahip olma (lehine / aleyhine)."""
    ms = [r for r in rows if t in (r["home"], r["away"])][-n:]
    if len(ms) < 3:
        return None
    acc = defaultdict(list)
    for r in ms:
        i, j = (0, 1) if r["home"] == t else (1, 0)
        for k in ("xg", "sh", "sot"):
            if r[k][i] is not None and r[k][j] is not None:
                acc[k + "_for"].append(r[k][i])
                acc[k + "_against"].append(r[k][j])
        if r["poss"][i] is not None:
            acc["poss"].append(r["poss"][i])
    return {"n": len(ms), **{k: round(sum(v) / len(v), 2) for k, v in acc.items() if v}}


def team_info(ev: dict, home: str, away: str) -> dict | None:
    """Maç dosyası için 11footy takım/oyuncu bilgisi (veri tarihi ile)."""
    if not ev:
        return None
    h, a = ev["find"](home), ev["find"](away)
    if not h or not a or h == a:
        return None
    side = lambda t: {"style": _style(ev["rows"], t), **(ev.get("squads", {}).get(t) or {})}
    return {"home": side(h), "away": side(a), "data_until": ev["source"]["last_match"], "source": "11footy (CC BY-NC 4.0)"}
