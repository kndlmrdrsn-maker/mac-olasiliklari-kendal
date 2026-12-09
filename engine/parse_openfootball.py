"""Football.TXT (OpenFootball) ayrıştırıcı.

İki satır biçimini destekler:
  A) "21:45  Ev  v  Deplasman   1-3 (1-2)"     (eski)
  B) "21:30   Ev  2-2 (0-0)  Deplasman"          (yeni)
     "        Ev   v   Deplasman"                (oynanmamış)
Gol satırları parantez içindedir; ev/deplasman golleri ';' ile ayrılır.
Gol dakikaları ancak sayıları skorla ve devre skoruyla tutarlıysa kabul edilir.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug",
                                       "Sep", "Oct", "Nov", "Dec"], 1)}
WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

RE_DATE = re.compile(r"^(?:\[)?(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\.?\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})(?:\s+(\d{4}))?\]?$")
RE_ROUND = re.compile(r"^▪\s*(.+)$")
RE_TIME = re.compile(r"^(\d{1,2}[:.]\d{2})\s+(.*)$")
SCORE = r"(\d+)-(\d+)(?:\s+\((\d+)-(\d+)\))?"
RE_A = re.compile(r"^(.+?)\s+v\s+(.+?)\s+" + SCORE + r"\s*$")
RE_B = re.compile(r"^(.+?)\s+" + SCORE + r"\s+(.+?)$")
RE_FIX = re.compile(r"^(.+?)\s+v\s+(.+?)$")
RE_MIN = re.compile(r"(\d+)'?(?:\s*\+\s*(\d+))?'")


def season_year(season: str, month: int) -> int:
    y1 = int(season[:4])
    if "-" not in season:  # takvim yılı sezonu (ör. "2026")
        return y1
    return y1 if month >= 7 else y1 + 1


def season_key(season: str) -> str:
    """Takvim yılı sezonlarını iç anahtara çevirir: "2026" -> "2026-27" (güncel sezon ile aynı anahtar)."""
    if "-" in season:
        return season
    y = int(season)
    return f"{y}-{str(y + 1)[2:]}"


def _minutes(text: str) -> list[tuple[int, int]]:
    """'53', 90+7'(p)' -> [(53,0),(90,7)]"""
    return [(int(a), int(b or 0)) for a, b in RE_MIN.findall(text)]


def _assign_goals(block: str, hg: int, ag: int, hth, hta):
    """Gol bloğunu (ev/deplasman dakika listeleri) döndürür; tutarsızsa None."""
    inner = block.strip()
    if inner.startswith("("):
        inner = inner[1:]
    if inner.endswith(")"):
        inner = inner[:-1]
    if ";" in inner:
        h_txt, a_txt = inner.split(";", 1)
        hm, am = _minutes(h_txt), _minutes(a_txt)
    else:
        m = _minutes(inner)
        if hg == 0:
            hm, am = [], m
        elif ag == 0:
            hm, am = m, []
        else:
            return None
    if len(hm) != hg or len(am) != ag:
        return None
    goals = [(mn, ex, "H") for mn, ex in hm] + [(mn, ex, "A") for mn, ex in am]
    if hth is not None:  # devre skoru ile tutarlılık
        h1 = sum(1 for mn, ex, t in goals if t == "H" and mn <= 45)
        a1 = sum(1 for mn, ex, t in goals if t == "A" and mn <= 45)
        if (h1, a1) != (hth, hta):
            return None
    goals.sort(key=lambda g: (g[0], g[1]))
    return [{"min": mn, "extra": ex, "team": t} for mn, ex, t in goals]


def parse_file(path: Path, league: str, season: str | None = None) -> list[dict]:
    season = season or re.match(r"(\d{4}(?:-\d{2})?)_", path.name).group(1)
    lines = path.read_text(encoding="utf-8").splitlines()
    matches: list[dict] = []
    cur_date = None
    cur_round = None
    cur_time = None
    i = 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        i += 1
        if not s or s.startswith("#") or s.startswith("="):
            continue
        m = RE_ROUND.match(s)
        if m:
            cur_round = m.group(1).strip()
            continue
        m = RE_DATE.match(s)
        if m:
            wd, mon, day, yr = m.groups()
            month = MONTHS[mon]
            if yr:
                cands = [int(yr)]
            else:  # yıl yazılmamışsa: sezonun iki yılından hafta günü tutanı seç
                y0 = season_year(season, month)
                cands = [y0] if "-" not in season else [y0] + [y for y in (int(season[:4]), int(season[:4]) + 1) if y != y0]
            cur_date = None
            for year in cands:
                d = date(year, month, int(day))
                if WD[d.weekday()] == wd:
                    cur_date = d
                    break
            if cur_date is None:
                raise ValueError(f"{path.name}: hafta günü uyuşmuyor: {s}")
            cur_time = None
            continue
        if s.startswith("("):
            # önceki maça ait gol bloğu (çok satırlı olabilir)
            block = s
            while block.count("(") > block.count(")") and i < len(lines):
                block += " " + lines[i].strip()
                i += 1
            if matches and matches[-1].get("_goal_block") is None and matches[-1]["hg"] is not None:
                matches[-1]["_goal_block"] = block
            continue
        note = None
        mn = re.search(r"\s*\[([^\]]*)\]\s*$", s)
        if mn:
            note = mn.group(1).strip().lower()
            s = s[:mn.start()].rstrip()
        s = re.sub(r"\s+@\s.*$", "", s)  # saha / seyirci notu
        m = RE_TIME.match(s)
        body = s
        if m:
            cur_time = m.group(1).replace(".", ":")
            body = m.group(2)
        rec = None
        ma = RE_A.match(body)
        if ma:
            h, a, hg, ag, x, y = ma.groups()
            rec = (h, a, hg, ag, x, y)
        else:
            mb = RE_B.match(body)
            if mb and not RE_FIX.match(body):
                h, hg, ag, x, y, a = mb.groups()
                rec = (h, a, hg, ag, x, y)
            else:
                mf = RE_FIX.match(body)
                if mf:
                    rec = (mf.group(1), mf.group(2), None, None, None, None)
        if rec is None:
            continue  # tanınmayan satır (not, açıklama vb.)
        h, a, hg, ag, x, y = rec
        if cur_date is None:
            raise ValueError(f"{path.name}: tarih olmadan maç satırı: {s}")
        hg = int(hg) if hg is not None else None
        ag = int(ag) if ag is not None else None
        if hg is not None and x is None and hg == 0 and ag == 0:
            x, y = 0, 0  # 0-0 maçta devre skoru zorunlu olarak 0-0
        matches.append({
            "league": league, "season": season_key(season), "round": cur_round,
            "date": cur_date.isoformat(), "time": cur_time,
            "home_raw": h.strip(), "away_raw": a.strip(),
            "hg": hg, "ag": ag,
            "hthg": int(x) if x is not None else None,
            "htag": int(y) if y is not None else None,
            "_goal_block": None,
            "note": note,
            # hükmen/iptal sonuçlar oynanmış futbolu temsil etmez -> eğitime girmez
            "awarded": bool(note and ("award" in note or "annul" in note or "cancel" in note)),
            "source": "openfootball",
        })
    for mt in matches:
        blk = mt.pop("_goal_block")
        mt["goals"] = (_assign_goals(blk, mt["hg"], mt["ag"], mt["hthg"], mt["htag"])
                       if blk and mt["hg"] is not None else ([] if mt["hg"] == 0 and mt["ag"] == 0 else None))
    return matches
