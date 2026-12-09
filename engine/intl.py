"""Millî takım modeli (tüm resmî ve özel millî maçlar).

Kaynak: martj42/international_results (CC0): 1872'den bugüne millî maç sonuçları, gol
dakikaları, golcüler ve penaltı bilgisi.

* Reyting: turnuva ağırlıklı, gol farkı çarpanlı Elo (ev sahibi avantajı yalnızca tarafsız
  olmayan sahada). Her maçın tahmini maç gününden önceki sonuçlarla yapılır.
* Gol modeli: reyting farkı → iki takımın gol beklentisi (Poisson GLM, zaman ağırlıklı).
* Yarılar: gol dakikası eksiksiz olan maçlardan devre skoru kurulur, yarı parametreleri öğrenilir.
* Golcü payları: son 4 yılda takımın gollerindeki pay (penaltı ve kendi kalesine ayrı).
"""
from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from datetime import date, timedelta

import numpy as np

from . import fetch
from .backtest import _record, calibration, score_records, _y
from .model import _fit_elo_goals, fit_half_params, joint

HFA = 100.0
XI = 0.0006
WINDOW_DAYS = 3650
MIN_RECENT = 8        # son 4 yılda en az maç (tahmin/hesaplayıcı için)
START = "1990-01-01"


def k_of(tournament: str) -> float:
    t = tournament.lower()
    if t == "fifa world cup":
        return 60.0
    if t in ("uefa euro", "copa américa", "african cup of nations", "afc asian cup", "gold cup",
             "concacaf championship", "ofc nations cup", "confederations cup"):
        return 50.0
    if "qualification" in t or "nations league" in t:
        return 40.0
    if t == "friendly":
        return 20.0
    return 30.0


def load(offline: bool = False, women: bool = False):
    repo, name = ("intl_women", "martj42/womens-international-results") if women else ("intl_results", "martj42/international_results")
    d = fetch.sync_repo(repo, offline=offline)
    meta = {"source": name, "url": f"https://github.com/{name}",
            "license": "Unlicense (kamu malı)" if women else "CC0-1.0 (kamu malı)", "fetched_at": fetch.utcnow_iso(),
            "source_updated_at": fetch.repo_updated_at(d), "source_commit": fetch.repo_commit(d)}
    pre = "intlw" if women else "intl"
    with open(d / "results.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    goals = defaultdict(list)
    gpath = d / "goalscorers.csv"
    with open(gpath, encoding="utf-8") if gpath.exists() else open(os.devnull) as f:
        for g in csv.DictReader(f):
            goals[(g["date"], g["home_team"], g["away_team"])].append(g)
    matches = []
    for r in rows:
        if r["date"] < START:
            continue
        played = r["home_score"] not in ("", "NA") and r["away_score"] not in ("", "NA")
        m = {"id": f"{pre}-{r['date']}-{r['home_team']}-{r['away_team']}".replace(" ", "_"),
             "date": r["date"], "season": r["date"][:4], "home": r["home_team"], "away": r["away_team"],
             "home_name": r["home_team"], "away_name": r["away_team"], "tournament": r["tournament"],
             "neutral": r["neutral"].upper() == "TRUE", "city": r["city"], "venue_country": r["country"],
             "hg": int(r["home_score"]) if played else None, "ag": int(r["away_score"]) if played else None,
             "hthg": None, "htag": None, "goals": None, "pens": None, "time": None}
        gl = goals.get((r["date"], r["home_team"], r["away_team"]), [])
        if played and gl and len(gl) == m["hg"] + m["ag"] and all(g["minute"] not in ("", "NA") for g in gl):
            gg = [{"min": int(float(g["minute"])), "extra": 0, "team": "H" if g["team"] == r["home_team"] else "A",
                   "pen": g["penalty"].upper() == "TRUE", "og": g["own_goal"].upper() == "TRUE", "scorer": g["scorer"]} for g in gl]
            if sum(g["team"] == "H" for g in gg) == m["hg"]:
                gg.sort(key=lambda g: g["min"])
                m["goals"] = gg
                m["hthg"] = sum(1 for g in gg if g["team"] == "H" and g["min"] <= 45)
                m["htag"] = sum(1 for g in gg if g["team"] == "A" and g["min"] <= 45)
                m["pens"] = sum(g["pen"] for g in gg)
        matches.append(m)
    return matches, goals, meta


def run_elo(matches):
    R: dict[str, float] = {}
    hist: dict[str, list] = defaultdict(list)
    played = sorted((m for m in matches if m["hg"] is not None), key=lambda m: (m["date"], m["id"]))
    by = defaultdict(list)
    for m in played:
        by[m["date"]].append(m)
    for d in sorted(by):
        day = by[d]
        lo = (date.fromisoformat(d) - timedelta(days=1461)).isoformat()
        for m in day:
            rh, ra = R.setdefault(m["home"], 1500.0), R.setdefault(m["away"], 1500.0)
            m["_d"] = (rh - ra + (0.0 if m["neutral"] else HFA)) / 400
            m["_nh"] = sum(1 for x in hist[m["home"]] if x >= lo)
            m["_na"] = sum(1 for x in hist[m["away"]] if x >= lo)
        for m in day:
            e = 1 / (1 + 10 ** (-m["_d"]))
            s = 1.0 if m["hg"] > m["ag"] else (0.5 if m["hg"] == m["ag"] else 0.0)
            gd = abs(m["hg"] - m["ag"])
            g = 1 if gd <= 1 else (1.5 if gd == 2 else (11 + gd) / 8)
            delta = k_of(m["tournament"]) * g * (s - e)
            R[m["home"]] += delta
            R[m["away"]] -= delta
            hist[m["home"]].append(d)
            hist[m["away"]].append(d)
    return R, hist


class GoalModel:
    def __init__(self, coef, half, n, cutoff, pen_share):
        self.coef, self.half, self.n, self.cutoff, self.pen_share = coef, half, n, cutoff, pen_share

    def rates(self, d):
        ah, bh, aa, ba = self.coef
        return float(np.exp(ah + bh * d)), float(np.exp(aa - ba * d))


def fit_goal_model(played, cutoff: date) -> GoalModel:
    lo = (cutoff - timedelta(days=WINDOW_DAYS)).isoformat()
    rows = [m for m in played if lo <= m["date"] < cutoff.isoformat() and "_d" in m
            and m["_nh"] >= MIN_RECENT and m["_na"] >= MIN_RECENT]
    age = np.array([(cutoff - date.fromisoformat(m["date"])).days for m in rows], float)
    w = np.exp(-XI * age)
    d = np.array([m["_d"] for m in rows])
    yh = np.array([m["hg"] for m in rows], float)
    ya = np.array([m["ag"] for m in rows], float)
    coef = _fit_elo_goals(d, yh, ya, w)
    ah, bh, aa, ba = coef
    half = fit_half_params(rows, np.exp(ah + bh * d), np.exp(aa - ba * d), w)
    gm = [m for m in rows if m["goals"] is not None]
    tot = sum(m["hg"] + m["ag"] for m in gm)
    pen = sum(m["pens"] for m in gm)
    return GoalModel(coef, half, len(rows), cutoff.isoformat(), pen / tot if tot else None)


def backtest(played, start: str, end: str | None):
    s, e = date.fromisoformat(start), (date.fromisoformat(end) if end else date.max)
    test = [m for m in played if s <= date.fromisoformat(m["date"]) < e and m["_nh"] >= MIN_RECENT and m["_na"] >= MIN_RECENT]
    recs, cache = [], {}
    pen_rows = []
    for m in test:
        cut = date.fromisoformat(m["date"]).replace(day=1)
        if cut not in cache:
            cache[cut] = fit_goal_model(played, cut)
        gm = cache[cut]
        lh, la = gm.rates(m["_d"])
        J = joint(lh, la, gm.half)
        r = _record(m, lh, la, J, cut, max(x["date"] for x in played if x["date"] < cut.isoformat()))
        r["friendly"] = m["tournament"] == "Friendly"
        r["half"], r["rho"] = gm.half, 0.0
        recs.append(r)
        if m["goals"] is not None and gm.pen_share:
            pen_rows.append((1 - np.exp(-gm.pen_share * (lh + la)), m["pens"] > 0))
    past = [m for m in played if (s - timedelta(days=730)).isoformat() <= m["date"] < start
            and m["_nh"] >= MIN_RECENT and m["_na"] >= MIN_RECENT]
    clim = None
    if past and recs:
        y = np.array([_y(m["hg"], m["ag"]) for m in past])
        p = np.bincount(y, minlength=3) / len(y)
        ou = np.mean([(m["hg"] + m["ag"]) > 2.5 for m in past])
        bt = np.mean([m["hg"] > 0 and m["ag"] > 0 for m in past])
        clim = score_records([dict(r, p=list(p), ou25=float(ou), btts=float(bt), p_score=1e-9) for r in recs])
        for k in ("score_logloss", "ht_n", "ht1x2_logloss", "htft_logloss"):  # yarı ve skor için frekans kıyası yok
            clim.pop(k, None)
    pen = None
    if pen_rows:
        p = np.array([x[0] for x in pen_rows])
        o = np.array([x[1] for x in pen_rows], float)
        base = np.mean([m["pens"] > 0 for m in past if m["goals"] is not None]) if past else o.mean()
        pen = {"n": len(pen_rows), "model_logloss": round(logloss_b(p, o), 4),
               "constant_logloss": round(logloss_b(np.full_like(p, base), o), 4)}
    return {"model": score_records(recs), "climatology": clim, "calibration": calibration(recs) if recs else {},
            "competitive_only": score_records([r for r in recs if not r["friendly"]]),
            "friendly_only": score_records([r for r in recs if r["friendly"]]),
            "penalty_goal": pen,
            "leakage_check": {"max_train_date_lt_match_date": all(r["train_max"] < r["date"] for r in recs), "n": len(recs)}}, recs


def logloss_b(p, o):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(o * np.log(p) + (1 - o) * np.log(1 - p)))


def scorer_shares(matches, today: str, years: int = 4) -> dict:
    """Takım -> [(oyuncu, pay, gol, penaltı golü, son gol tarihi)] (son `years` yıl, kendi kalesine hariç)."""
    lo = (date.fromisoformat(today) - timedelta(days=365 * years)).isoformat()
    recent = (date.fromisoformat(today) - timedelta(days=730)).isoformat()
    team_goals = Counter()
    pl = defaultdict(lambda: [0, 0, ""])
    for m in matches:
        if m["hg"] is None or m["date"] < lo:
            continue
        team_goals[m["home"]] += m["hg"]
        team_goals[m["away"]] += m["ag"]
        for g in m["goals"] or []:
            if g["og"]:
                continue
            t = m["home"] if g["team"] == "H" else m["away"]
            k = (t, g["scorer"])
            pl[k][0] += 1
            pl[k][1] += int(g["pen"])
            pl[k][2] = max(pl[k][2], m["date"])
    out = defaultdict(list)
    for (t, name), (n, npen, last) in pl.items():
        if n >= 2 and last >= recent and team_goals[t] > 0:
            out[t].append({"player": name, "share": round(n / team_goals[t], 4), "goals": n, "pen_goals": npen, "last": last})
    for t in out:
        out[t].sort(key=lambda x: -x["share"])
        out[t] = out[t][:8]
    return dict(out)


TR = {
    "Turkey": "Türkiye", "Germany": "Almanya", "England": "İngiltere", "France": "Fransa", "Spain": "İspanya",
    "Italy": "İtalya", "Netherlands": "Hollanda", "Portugal": "Portekiz", "Belgium": "Belçika", "Croatia": "Hırvatistan",
    "Brazil": "Brezilya", "Argentina": "Arjantin", "Uruguay": "Uruguay", "Colombia": "Kolombiya", "Mexico": "Meksika",
    "United States": "ABD", "Canada": "Kanada", "Japan": "Japonya", "South Korea": "Güney Kore", "North Korea": "Kuzey Kore",
    "Australia": "Avustralya", "Morocco": "Fas", "Senegal": "Senegal", "Egypt": "Mısır", "Nigeria": "Nijerya",
    "Algeria": "Cezayir", "Tunisia": "Tunus", "Ghana": "Gana", "Cameroon": "Kamerun", "Ivory Coast": "Fildişi Sahili",
    "Mali": "Mali", "South Africa": "Güney Afrika", "Switzerland": "İsviçre", "Austria": "Avusturya", "Denmark": "Danimarka",
    "Sweden": "İsveç", "Norway": "Norveç", "Finland": "Finlandiya", "Iceland": "İzlanda", "Poland": "Polonya",
    "Czech Republic": "Çekya", "Slovakia": "Slovakya", "Hungary": "Macaristan", "Romania": "Romanya", "Bulgaria": "Bulgaristan",
    "Serbia": "Sırbistan", "Bosnia and Herzegovina": "Bosna-Hersek", "Montenegro": "Karadağ", "Albania": "Arnavutluk",
    "North Macedonia": "Kuzey Makedonya", "Slovenia": "Slovenya", "Greece": "Yunanistan", "Cyprus": "Kıbrıs Rum Kesimi",
    "Ukraine": "Ukrayna", "Russia": "Rusya", "Belarus": "Belarus", "Georgia": "Gürcistan", "Armenia": "Ermenistan",
    "Azerbaijan": "Azerbaycan", "Kazakhstan": "Kazakistan", "Scotland": "İskoçya", "Wales": "Galler",
    "Northern Ireland": "Kuzey İrlanda", "Republic of Ireland": "İrlanda", "Israel": "İsrail", "Luxembourg": "Lüksemburg",
    "Malta": "Malta", "Estonia": "Estonya", "Latvia": "Letonya", "Lithuania": "Litvanya", "Moldova": "Moldova",
    "Kosovo": "Kosova", "Faroe Islands": "Faroe Adaları", "Andorra": "Andorra", "San Marino": "San Marino",
    "Liechtenstein": "Lihtenştayn", "Gibraltar": "Cebelitarık", "Saudi Arabia": "Suudi Arabistan", "Iran": "İran",
    "Iraq": "Irak", "Qatar": "Katar", "United Arab Emirates": "BAE", "Jordan": "Ürdün", "Syria": "Suriye",
    "Lebanon": "Lübnan", "Oman": "Umman", "Kuwait": "Kuveyt", "Bahrain": "Bahreyn", "Uzbekistan": "Özbekistan",
    "China PR": "Çin", "India": "Hindistan", "Indonesia": "Endonezya", "Thailand": "Tayland", "Vietnam": "Vietnam",
    "Chile": "Şili", "Peru": "Peru", "Ecuador": "Ekvador", "Paraguay": "Paraguay", "Bolivia": "Bolivya",
    "Venezuela": "Venezuela", "Costa Rica": "Kosta Rika", "Panama": "Panama", "Jamaica": "Jamaika", "Honduras": "Honduras",
    "New Zealand": "Yeni Zelanda", "DR Congo": "Demokratik Kongo", "Burkina Faso": "Burkina Faso", "Cape Verde": "Yeşil Burun Adaları",
    "Kyrgyzstan": "Kırgızistan", "Turkmenistan": "Türkmenistan", "Tajikistan": "Tacikistan", "Palestine": "Filistin",
    "Libya": "Libya", "Sudan": "Sudan", "Ethiopia": "Etiyopya", "Kenya": "Kenya", "Zambia": "Zambiya", "Angola": "Angola",
    "Gabon": "Gabon", "Guinea": "Gine", "Benin": "Benin", "Haiti": "Haiti", "Curaçao": "Curaçao", "El Salvador": "El Salvador",
    "Guatemala": "Guatemala", "Trinidad and Tobago": "Trinidad ve Tobago",
}


def tr_name(n: str) -> str:
    return TR.get(n, n)


TOURN_TR = {
    "friendly": "Hazırlık maçı", "fifa world cup": "Dünya Kupası", "uefa euro": "Avrupa Şampiyonası",
    "uefa nations league": "UEFA Uluslar Ligi", "concacaf nations league": "CONCACAF Uluslar Ligi",
    "copa américa": "Copa América", "african cup of nations": "Afrika Uluslar Kupası", "afc asian cup": "Asya Kupası",
    "gold cup": "CONCACAF Altın Kupa", "ofc nations cup": "OFC Uluslar Kupası", "arab cup": "Arap Kupası",
    "confederations cup": "Konfederasyonlar Kupası", "fifa series": "FIFA Serisi",
}


def tournament_tr(t: str) -> str:
    k = t.lower()
    if k in TOURN_TR:
        return TOURN_TR[k]
    if k.endswith(" qualification") and k[:-14] in TOURN_TR:
        return TOURN_TR[k[:-14]] + " elemeleri"
    return t


def team_table(R, hist, today: str):
    lo = (date.fromisoformat(today) - timedelta(days=1461)).isoformat()
    out = []
    for t, r in R.items():
        n = sum(1 for x in hist[t] if x >= lo)
        if n >= MIN_RECENT:
            out.append({"id": t, "name": tr_name(t), "R": round(r, 1), "n4y": n})
    out.sort(key=lambda x: -x["R"])
    return out
