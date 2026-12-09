"""Küresel kulüp modeli: ligler arası ve kupa maçları.

Lig modeli yalnızca aynı ligin takımlarını karşılaştırabilir. Kupa ve Avrupa kupası
maçları için tüm kulüp maçlarını (ligler + kupalar) kronolojik işleyen çevrimiçi bir
reyting kullanılır:

  etkin güç R = takımın lig içi reytingi r + liginin reytingi L

* Lig maçı: yalnızca r güncellenir (L iki takım için aynıdır, sadeleşir).
* Ligler arası maç (Avrupa kupası, alt/üst lig kupa maçı): r ile birlikte iki ligin L'si de
  güncellenir. Böylece liglerin göreli gücü yalnızca birbirleriyle oynanan maçlardan öğrenilir.
* Takım lig değiştirirse (küme düşme/çıkma) etkin gücü korunacak şekilde r yeniden ölçeklenir.
* Başlangıç varsayımı: 1. ligler L=0, 2. ligler L=−150 (ilk kupa maçlarından itibaren veriyle düzelir).

Her maçın tahmini, o maçın TARİHİNDEN önceki sonuçlarla hesaplanan reytinglerle yapılır
(aynı günün sonuçları birbirini etkilemez). Reyting farkı → gol beklentisi ilişkisi
(Poisson GLM) ve yarı parametreleri her ay başında, yalnızca önceki maçlarla yeniden kurulur.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from . import fetch
from .backtest import _record, score_records, calibration, _y
from .config import CC_COUNTRY, CUP_SEASONS, CUPS, INTL_CLUB, EURO_OF_FIRST, LEAGUES, season_dash
from .markets import from_joint
from .metrics import logloss
from .model import _fit_elo_goals, fit_half_params, joint
from .parse_openfootball import parse_file
from .parse_wikipedia import parse_football_boxes
from .teams import canon

HFA = 60.0
K_TEAM = 20.0
K_LEAGUE = 5.0
TIER2_START = -150.0
NEW_TEAM_OFFSET = -50.0
XI = 0.002
WINDOW_DAYS = 1100
MIN_RECENT = 10          # tahmin için son 365 günde gereken en az maç
RE_CC = re.compile(r"\(([A-Z]{3})\)\s*$")


def _g(gd: int) -> float:
    gd = abs(gd)
    return 1.0 if gd <= 1 else (1.5 if gd == 2 else (11 + gd) / 8)


# ---------------------------------------------------------------- veri

class Resolver:
    """Kupa takım adlarını lig takım anahtarlarına bağlar (ülke içinde)."""

    def __init__(self, leagues_data: dict):
        self.keys = defaultdict(set)        # ülke -> lig takım anahtarları
        self.targets = defaultdict(dict)    # ülke -> wikipedia hedefi -> anahtar
        self.names = {}                     # gid -> görünen ad
        for lg, (ms, rep) in leagues_data.items():
            c = LEAGUES[lg]["country"]
            for m in ms:
                self.keys[c].update((m["home"], m["away"]))
                self.names[f"{c}:{m['home']}"] = m["home_name"]
                self.names[f"{c}:{m['away']}"] = m["away_name"]
            for t, k in rep.get("wiki_targets", {}).items():
                self.targets[c][t] = k

    def gid(self, raw: str, country: str | None, target: str | None = None, cc: str | None = None) -> str:
        key = canon(RE_CC.sub("", raw))
        if country in self.keys:
            ks = self.keys[country]
            if target and target in self.targets[country]:
                return f"{country}:{self.targets[country][target]}"
            if key in ks:
                return f"{country}:{key}"
            tk = canon(target) if target else None
            if tk and tk in ks:
                return f"{country}:{tk}"
            tok = set(key.split())
            cands = [k for k in ks if tok and (tok <= set(k.split()) or set(k.split()) <= tok)]
            if len(cands) == 1:
                return f"{country}:{cands[0]}"
        return f"x:{country or cc or '?'}:{key}"


def european_matches(res: Resolver, offline: bool) -> tuple[list[dict], list[dict]]:
    """OpenFootball Avrupa kupası arşivi + eksik sezon/kupalar için Wikipedia maç kutuları."""
    out, srcs = [], []
    d = fetch.sync_repo("champions-league", offline=offline)
    srcs.append({"source": "openfootball/champions-league", "url": "https://github.com/openfootball/champions-league",
                 "license": "CC0-1.0 (kamu malı)", "source_updated_at": fetch.repo_updated_at(d)})
    have = set()
    for sd in sorted(p for p in d.iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)):
        if sd.name < EURO_OF_FIRST:
            continue
        for f in sorted(sd.glob("*.txt")):
            comp = {"cl": "ucl", "clq": "ucl", "el": "uel", "elq": "uel", "conf": "uecl", "confq": "uecl"}.get(f.stem)
            if not comp:
                continue
            try:
                ms = parse_file(f, comp, sd.name)
            except ValueError:
                continue
            have.add((comp, sd.name, "q" if f.stem.endswith("q") else "main"))
            for m in ms:
                ch, ca = RE_CC.search(m["home_raw"]), RE_CC.search(m["away_raw"])
                ch, ca = (ch.group(1) if ch else None), (ca.group(1) if ca else None)
                m.update({"comp": comp, "cup": True,
                          "home_gid": res.gid(m["home_raw"], CC_COUNTRY.get(ch), cc=ch),
                          "away_gid": res.gid(m["away_raw"], CC_COUNTRY.get(ca), cc=ca),
                          "home_name": RE_CC.sub("", m["home_raw"]).strip(), "away_name": RE_CC.sub("", m["away_raw"]).strip(),
                          "id": f"{comp}-{sd.name}-{canon(RE_CC.sub('', m['home_raw']))}-{canon(RE_CC.sub('', m['away_raw']))}-{m['date']}".replace(" ", "_"),
                          "neutral": "final" in (m.get("round") or "").lower() and "semi" not in (m.get("round") or "").lower()
                          and "quarter" not in (m.get("round") or "").lower()})
                out.append(m)
    for comp in ("ucl", "uel", "uecl"):
        for season in CUP_SEASONS:
            need_main = (comp, season, "main") not in have
            need_q = (comp, season, "q") not in have
            pages = [p for p in CUPS[comp]["pages"] if (("qualifying" in p and need_q) or ("qualifying" not in p and need_main))]
            ms, s2 = wiki_cup_pages(comp, season, pages, res, CUPS[comp]["country"], offline)
            out += ms
            srcs += s2
    return out, srcs


def wiki_cup_pages(comp: str, season: str, pages: list[str], res: Resolver, country: str, offline: bool):
    out, srcs = [], []
    for i, tpl in enumerate(pages):
        page = tpl.replace("{y}", season_dash(season)).replace("{cy}", season[:4]).replace("{y2}", str(int(season[:4]) + 1))
        try:
            p = fetch.wikipedia_wikitext(page, f"{comp}{i}", season, offline=offline)
            boxes = parse_football_boxes(p.read_text(encoding="utf-8"))
        except Exception as e:
            srcs.append({"source": "Wikipedia (en)", "page": page, "error": str(e)[:200]})
            continue
        meta = fetch.read_meta(p)
        srcs.append({k: meta.get(k) for k in ("source", "page", "url", "license", "fetched_at", "source_updated_at")} | {"matches": len(boxes)})
        for k, b in enumerate(boxes):
            intl = country == "Avrupa" or comp in INTL_CLUB
            hc = CC_COUNTRY.get(b.get("home_cc")) if intl else country
            ac = CC_COUNTRY.get(b.get("away_cc")) if intl else country
            hg = res.gid(b["home_raw"], hc, b["home_target"], b.get("home_cc"))
            ag = res.gid(b["away_raw"], ac, b["away_target"], b.get("away_cc"))
            m = dict(b)
            m.update({"comp": comp, "season": season, "cup": True, "home_gid": hg, "away_gid": ag,
                      "home_name": b["home_raw"], "away_name": b["away_raw"], "round": None,
                      "source": "wikipedia", "date_approx": False,
                      "id": f"{comp}-{season}-{canon(b['home_raw'])}-{canon(b['away_raw'])}-{b['date']}".replace(" ", "_")})
            out.append(m)
    return out, srcs


def domestic_cups(res: Resolver, offline: bool) -> tuple[list[dict], list[dict]]:
    out, srcs = [], []
    for comp, cfg in CUPS.items():
        if comp in ("ucl", "uel", "uecl"):
            continue
        for season in CUP_SEASONS:
            ms, s2 = wiki_cup_pages(comp, season, cfg["pages"], res, cfg["country"], offline)
            out += ms
            srcs += s2
    return out, srcs


# ---------------------------------------------------------------- reyting

class Ratings:
    def __init__(self):
        self.r: dict[str, float] = {}
        self.pool: dict[str, str] = {}
        self.L: dict[str, float] = {}
        self.history: dict[str, list] = defaultdict(list)   # gid -> maç tarihleri
        self.season = None

    def _pool_start(self, pool: str) -> float:
        if pool in LEAGUES:
            return 0.0 if LEAGUES[pool]["tier"] == 1 else TIER2_START
        return 0.0

    def ensure(self, gid: str, pool: str):
        self.L.setdefault(pool, self._pool_start(pool))
        if gid not in self.r:
            members = [self.r[t] for t, p in self.pool.items() if p == pool]
            self.r[gid] = (np.mean(members) if members else 0.0) + (NEW_TEAM_OFFSET if members else 0.0)
            self.pool[gid] = pool
        elif self.pool[gid] != pool and not pool.startswith("x:"):
            old = self.pool[gid]   # lig değişti: etkin güç korunur
            self.r[gid] += self.L.get(old, 0.0) - self.L[pool]
            self.pool[gid] = pool

    def R(self, gid: str) -> float:
        return self.r[gid] + self.L[self.pool[gid]]

    def new_season(self):
        by = defaultdict(list)
        for t, p in self.pool.items():
            by[p].append(t)
        for p, ts in by.items():
            mean = np.mean([self.r[t] for t in ts])
            for t in ts:
                self.r[t] -= (self.r[t] - mean) / 3


def run_ratings(all_matches: list[dict]):
    """Tüm kulüp maçlarını kronolojik işler. Her maça maç günü öncesi farkı ('d') yazar.
    Lig maçlarında takımın havuzu = ligi; kupa maçlarında takımın son bilinen havuzu."""
    rt = Ratings()
    played = sorted((m for m in all_matches if m["hg"] is not None and not m.get("awarded")),
                    key=lambda m: (m["date"], m.get("time") or "", m["id"]))
    by_date = defaultdict(list)
    for m in played:
        by_date[m["date"]].append(m)
    for d in sorted(by_date):
        day = by_date[d]
        season = f"{int(d[:4]) - (1 if int(d[5:7]) < 7 else 0)}"
        if season != rt.season:
            if rt.season is not None:
                rt.new_season()
            rt.season = season
        for m in day:   # önce o günün tüm maç öncesi değerleri
            for side in ("home", "away"):
                g = m[f"{side}_gid"]
                if not m.get("cup"):
                    pool = m["league"]
                else:
                    pool = rt.pool.get(g) or ("x:" + (g.split(":")[1] if g.startswith("x:") else g.split(":")[0]))
                rt.ensure(g, pool)
            m["_Rh"], m["_Ra"] = rt.R(m["home_gid"]), rt.R(m["away_gid"])
            m["_d"] = (m["_Rh"] - m["_Ra"] + (0.0 if m.get("neutral") else HFA)) / 400
            m["_nh"] = sum(1 for x in rt.history[m["home_gid"]] if x >= _minus(d, 365))
            m["_na"] = sum(1 for x in rt.history[m["away_gid"]] if x >= _minus(d, 365))
        for m in day:   # sonra güncelle
            h, a = m["home_gid"], m["away_gid"]
            e = 1 / (1 + 10 ** (-m["_d"]))
            s = 1.0 if m["hg"] > m["ag"] else (0.5 if m["hg"] == m["ag"] else 0.0)
            gk = _g(m["hg"] - m["ag"]) * (s - e)
            rt.r[h] += K_TEAM * gk
            rt.r[a] -= K_TEAM * gk
            ph, pa = rt.pool[h], rt.pool[a]
            if ph != pa:
                rt.L[ph] += K_LEAGUE * gk
                rt.L[pa] -= K_LEAGUE * gk
            rt.history[h].append(d)
            rt.history[a].append(d)
    return rt


def _minus(d: str, days: int) -> str:
    return (date.fromisoformat(d) - timedelta(days=days)).isoformat()


def pre_state(rt: Ratings, m: dict, today: str):
    """Gelecek maç için güncel reytinglerle fark ve son 365 gün maç sayıları."""
    out = {}
    for side in ("home", "away"):
        g = m[f"{side}_gid"]
        out[side] = (rt.R(g) if g in rt.r else None, sum(1 for x in rt.history.get(g, []) if x >= _minus(today, 365)))
    if out["home"][0] is None or out["away"][0] is None:
        return None, out
    return (out["home"][0] - out["away"][0] + (0.0 if m.get("neutral") else HFA)) / 400, out


# ---------------------------------------------------------------- gol modeli

class GoalModel:
    def __init__(self, coef, half, n, cutoff):
        self.coef, self.half, self.n, self.cutoff = coef, half, n, cutoff

    def rates(self, d: float):
        ah, bh, aa, ba = self.coef
        return float(np.exp(ah + bh * d)), float(np.exp(aa - ba * d))


def fit_goal_model(played: list[dict], cutoff: date) -> GoalModel:
    lo = (cutoff - timedelta(days=WINDOW_DAYS)).isoformat()
    rows = [m for m in played if lo <= m["date"] < cutoff.isoformat() and "_d" in m]
    age = np.array([(cutoff - date.fromisoformat(m["date"])).days for m in rows], float)
    w = np.exp(-XI * age)
    # kupa/ligler arası maçlar az ve hedef dağılım onlar: ağırlıklarını artır
    w *= np.array([3.0 if m.get("cup") else 1.0 for m in rows])
    d = np.array([m["_d"] for m in rows])
    yh = np.array([m["hg"] for m in rows], float)
    ya = np.array([m["ag"] for m in rows], float)
    coef = _fit_elo_goals(d, yh, ya, w)
    ah, bh, aa, ba = coef
    half = fit_half_params(rows, np.exp(ah + bh * d), np.exp(aa - ba * d), w)
    return GoalModel(coef, half, len(rows), cutoff.isoformat())


def _month_start(d: date) -> date:
    return d.replace(day=1)


def backtest(played: list[dict], start: str, end: str | None) -> dict:
    """Kupa/ligler arası maçlar için ileri yürüyen sınav (aylık yeniden kurulum) + frekans kıyası."""
    s = date.fromisoformat(start)
    e = date.fromisoformat(end) if end else date.max
    test = [m for m in played if m.get("cup") and s <= date.fromisoformat(m["date"]) < e
            and m.get("_nh", 0) >= MIN_RECENT and m.get("_na", 0) >= MIN_RECENT]
    recs, cache = [], {}
    for m in test:
        cut = _month_start(date.fromisoformat(m["date"]))
        if cut not in cache:
            cache[cut] = fit_goal_model(played, cut)
        gm = cache[cut]
        lh, la = gm.rates(m["_d"])
        J = joint(lh, la, gm.half)
        mm = dict(m, home_name=m["home_name"], away_name=m["away_name"])
        r = _record(mm, lh, la, J, cut, max(x["date"] for x in played if x["date"] < cut.isoformat()))
        r["comp"] = m["comp"]
        r["half"], r["rho"] = gm.half, 0.0
        recs.append(r)
    # frekans (iklim) temel modeli: test başlangıcından önceki 2 yılın kupa maçları
    past = [m for m in played if m.get("cup") and _minus(start, 730) <= m["date"] < start]
    clim = None
    if past:
        y = np.array([_y(m["hg"], m["ag"]) for m in past])
        p = np.bincount(y, minlength=3) / len(y)
        ou = np.mean([(m["hg"] + m["ag"]) > 2.5 for m in past])
        bt = np.mean([m["hg"] > 0 and m["ag"] > 0 for m in past])
        crec = [dict(r, p=list(p), ou25=float(ou), btts=float(bt), p_score=1e-9) for r in recs]
        clim = score_records(crec)
        for k in ("score_logloss", "ht_n", "ht1x2_logloss", "htft_logloss"):  # yarı ve skor için frekans kıyası yok
            clim.pop(k, None)
    # penaltı golü: test öncesi kupa maçlarındaki penaltı golü payı × gol beklentisi
    pen = None
    share = pen_share([m for m in played if m["date"] < start])
    pr = [(1 - np.exp(-share * (r["lh"] + r["la"])), m["pens"] > 0) for r, m in zip(recs, test) if m.get("pens") is not None] if share else []
    if pr:
        pp = np.array([x[0] for x in pr])
        oo = np.array([x[1] for x in pr], float)
        base = np.mean([m["pens"] > 0 for m in past if m.get("pens") is not None]) if past else oo.mean()
        pen = {"n": len(pr), "share": round(share, 4), "model_logloss": round(_llb(pp, oo), 4),
               "constant_logloss": round(_llb(np.full_like(pp, base), oo), 4)}
    return {"model": score_records(recs), "climatology": clim, "calibration": calibration(recs) if recs else {},
            "penalty_goal": pen,
            "by_comp": {c: score_records([r for r in recs if r["comp"] == c]) for c in sorted({r["comp"] for r in recs})},
            "leakage_check": {"max_train_date_lt_match_date": all(r["train_max"] < r["date"] for r in recs), "n": len(recs)}}, recs


def pen_share(ms) -> float | None:
    gm = [m for m in ms if m.get("pens") is not None and m.get("hg") is not None]
    tot = sum(m["hg"] + m["ag"] for m in gm)
    return sum(m["pens"] for m in gm) / tot if len(gm) >= 300 and tot else None


def _llb(p, o):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(o * np.log(p) + (1 - o) * np.log(1 - p)))


def team_table(rt: Ratings, res: Resolver, extra_names: dict, today: str) -> list[dict]:
    out = []
    for g in rt.r:
        n = sum(1 for x in rt.history[g] if x >= _minus(today, 365))
        if n < MIN_RECENT or g.startswith("x:"):
            continue
        country = g.split(":")[0]
        pool = rt.pool[g]
        out.append({"id": g, "name": res.names.get(g) or extra_names.get(g, g.split(":")[-1]),
                    "country": country, "league": LEAGUES[pool]["name"] if pool in LEAGUES else None,
                    "R": round(rt.R(g), 1), "n365": n})
    out.sort(key=lambda t: -t["R"])
    return out
