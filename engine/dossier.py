"""Maç dosyası: iki takımın bütün kulvarlardaki son maçları, birbirleriyle geçmişi, puan tablosu konumu,
dinlenme ve maç yoğunluğu. Yalnızca kayıtlı sonuçlardan türetilir; maçtan önce bilinmeyen hiçbir şey kullanılmaz.

Girdi: lig + kupa maçlarının tamamı (takım kimliği `home_gid` / `away_gid` = "ülke:anahtar", kapsam dışı rakipler "x:…").
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from .config import CUPS, LEAGUES, current_season

N_FORM = 20     # gösterilen son maç sayısı
N_SUM = 10      # özet istatistik penceresi
N_H2H = 10


def _comp(m) -> str:
    if m.get("league") in LEAGUES:
        return LEAGUES[m["league"]]["name"]
    c = CUPS.get(m.get("comp"))
    return c["name"] if c else (m.get("comp") or "")


def _res(gf, ga) -> str:
    return "G" if gf > ga else ("B" if gf == ga else "M")


class Dossier:
    def __init__(self, allm: list[dict], today: date):
        self.today = today
        self.by = defaultdict(list)
        self.names = {}
        for m in allm:
            if not m.get("date") or not m.get("home_gid") or not m.get("away_gid"):
                continue
            for side in ("home", "away"):
                g = m[f"{side}_gid"]
                self.by[g].append(m)
                if not g.startswith("x:") or g not in self.names:
                    self.names[g] = m.get(f"{side}_name") or g.split(":")[-1]
        for g in self.by:
            self.by[g].sort(key=lambda m: (m["date"], m.get("time") or "", m["id"]))
        self.tables = self._tables(allm)

    # ------------------------------------------------------------ puan tablosu
    def _tables(self, allm) -> dict:
        """Lig başına güncel sezon tablosu; takım kimliği → satır."""
        out = {}
        per = defaultdict(list)
        for m in allm:
            if m.get("league") in LEAGUES:
                per[m["league"]].append(m)
        for lg, ms in per.items():
            cs = current_season(lg, self.today)
            cur = [m for m in ms if m.get("season") == cs]
            t = defaultdict(lambda: {"p": 0, "pts": 0, "gf": 0, "ga": 0, "left": 0})
            for m in cur:
                for side, o in (("home", "away"), ("away", "home")):
                    r = t[m[f"{side}_gid"]]
                    if m["hg"] is None:
                        r["left"] += 1
                        continue
                    gf, ga = (m["hg"], m["ag"]) if side == "home" else (m["ag"], m["hg"])
                    r["p"] += 1
                    r["gf"] += gf
                    r["ga"] += ga
                    r["pts"] += 3 if gf > ga else (1 if gf == ga else 0)
            rows = sorted(t.items(), key=lambda kv: (-kv[1]["pts"], -(kv[1]["gf"] - kv[1]["ga"]), -kv[1]["gf"], kv[0]))
            n = len(rows)
            if n < 6:
                continue
            pts = [r["pts"] for _, r in rows]
            for i, (g, r) in enumerate(rows):
                out[g] = {"league": lg, "pos": i + 1, "n": n, "pts": r["pts"], "p": r["p"], "left": r["left"],
                          "gd": r["gf"] - r["ga"], "to_first": pts[0] - r["pts"], "to_4": pts[3] - r["pts"],
                          "over_drop": r["pts"] - pts[n - 3]}  # son 3'ün ilkiyle fark (pozitif = üstünde)
        return out

    def table_context(self, g) -> dict | None:
        r = self.tables.get(g)
        if not r:
            return None
        if r["pos"] == 1:
            goal = "Lider" + (f"; ikinciyle {r['pts'] - self._pts_at(r['league'], 2)} puan fark" if r["n"] > 1 else "")
        elif r["pos"] <= 3 and r["to_first"] <= 6:
            goal = f"Şampiyonluk yarışında (lidere {r['to_first']} puan)"
        elif r["pos"] > r["n"] - 3:
            goal = "Son 3 içinde" + (f" (güvenli bölgeye {self._pts_at(r['league'], r['n'] - 3) - r['pts']} puan)")
        elif r["over_drop"] <= 4:
            goal = f"Son 3'e yakın ({r['over_drop']} puan üstünde)"
        elif r["pos"] <= 8 and r["to_4"] <= 6:
            goal = f"İlk 4 yarışında" + (f" (4.'ye {r['to_4']} puan)" if r["to_4"] > 0 else "")
        else:
            goal = "Orta sıralarda"
        return {**r, "goal": goal}

    def _pts_at(self, lg, pos) -> int:
        for r in self.tables.values():
            if r["league"] == lg and r["pos"] == pos:
                return r["pts"]
        return 0

    # ------------------------------------------------------------ takım
    def _played(self, g, before: str):
        return [m for m in self.by.get(g, []) if m["hg"] is not None and m["date"] < before]

    def team(self, g, before: str, venue: str) -> dict:
        ps = self._played(g, before)
        rows = []
        for m in reversed(ps[-N_FORM:]):
            home = m["home_gid"] == g
            gf, ga = (m["hg"], m["ag"]) if home else (m["ag"], m["hg"])
            opp = m["away_gid"] if home else m["home_gid"]
            rows.append([m["date"], _comp(m), "E" if home else "D", self.names.get(opp, opp.split(":")[-1]), gf, ga])
        last = rows[:N_SUM]
        ven = [r for r in rows if r[2] == ("E" if venue == "home" else "D")][:N_SUM]

        def summ(rs):
            if not rs:
                return None
            return {"n": len(rs), "w": sum(r[4] > r[5] for r in rs), "d": sum(r[4] == r[5] for r in rs),
                    "l": sum(r[4] < r[5] for r in rs), "gf": round(sum(r[4] for r in rs) / len(rs), 2),
                    "ga": round(sum(r[5] for r in rs) / len(rs), 2),
                    "o25": sum(r[4] + r[5] > 2.5 for r in rs), "btts": sum(r[4] > 0 and r[5] > 0 for r in rs),
                    "cs": sum(r[5] == 0 for r in rs), "fts": sum(r[4] == 0 for r in rs)}
        streak = ""
        if rows:
            first = _res(rows[0][4], rows[0][5])
            k = 0
            if first == "M":
                while k < len(rows) and rows[k][4] < rows[k][5]:
                    k += 1
                streak = f"Son {k} maçı kaybetti" if k >= 2 else ""
            else:
                while k < len(rows) and rows[k][4] >= rows[k][5]:
                    k += 1
                w = 0
                while w < len(rows) and rows[w][4] > rows[w][5]:
                    w += 1
                streak = f"Son {w} maçı kazandı" if w >= 3 else (f"{k} maçtır yenilmiyor" if k >= 3 else "")
        return {"form": rows, "last": summ(last), "venue": summ(ven), "streak": streak}

    def schedule(self, g, d: str, mid: str) -> dict:
        ms = self.by.get(g, [])
        prev = [m for m in ms if m["date"] < d and m["hg"] is not None]
        nxt = [m for m in ms if m["date"] > d and m["id"] != mid]
        dd = date.fromisoformat(d)
        out = {"n14": sum(1 for m in prev if (dd - date.fromisoformat(m["date"])).days <= 14)}
        if prev:
            out["rest"] = (dd - date.fromisoformat(prev[-1]["date"])).days
            out["prev_comp"] = _comp(prev[-1])
        if nxt:
            out["next_days"] = (date.fromisoformat(nxt[0]["date"]) - dd).days
            out["next_comp"] = _comp(nxt[0])
            o = nxt[0]["away_gid"] if nxt[0]["home_gid"] == g else nxt[0]["home_gid"]
            out["next_opp"] = self.names.get(o, o.split(":")[-1])
        return out

    def h2h(self, gh, ga, before: str) -> dict | None:
        ms = [m for m in self._played(gh, before) if {m["home_gid"], m["away_gid"]} == {gh, ga}]
        if not ms:
            return None
        rows = []
        w = d = l = 0
        for m in reversed(ms[-N_H2H:]):
            hs, as_ = (m["hg"], m["ag"]) if m["home_gid"] == gh else (m["ag"], m["hg"])
            w += hs > as_
            d += hs == as_
            l += hs < as_
            rows.append([m["date"], _comp(m), self.names.get(m["home_gid"]), m["hg"], m["ag"], self.names.get(m["away_gid"])])
        return {"n": len(ms), "shown": rows, "w": w, "d": d, "l": l}

    # ------------------------------------------------------------ maç
    def build(self, gh: str, ga: str, d: str, mid: str) -> dict | None:
        if not gh or not ga or gh.startswith("x:") and ga.startswith("x:"):
            return None
        return {"home": {**self.team(gh, d, "home"), "table": self.table_context(gh), "sched": self.schedule(gh, d, mid)},
                "away": {**self.team(ga, d, "away"), "table": self.table_context(ga), "sched": self.schedule(ga, d, mid)},
                "h2h": self.h2h(gh, ga, d)}
