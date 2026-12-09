"""Wikipedia 'sports results' modülündeki sonuç matrisini ayrıştırır.

Matris yalnızca tam maç skorunu verir (tarih ve devre skoru yok). Tarih,
OpenFootball fikstüründen (planlanan tarih) alınır ve 'date_approx' ile işaretlenir.
"""
from __future__ import annotations

import re

from .teams import canon

RE_SCORE = re.compile(r"^\s*(\d+)\s*[–−\-]\s*(\d+)")


def _clean(v: str) -> str:
    v = re.sub(r"<!--.*?-->", "", v, flags=re.S)
    v = re.sub(r"<ref[^>]*/>", "", v)
    v = re.sub(r"<ref.*?</ref>", "", v, flags=re.S)
    v = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", v)  # [[hedef|görünen]] -> görünen
    v = re.sub(r"\[\[([^\]]*)\]\]", r"\1", v)
    return v.replace("&nbsp;", " ").strip()


def _balanced(text: str, i: int) -> str:
    """text[i]'de başlayan {{ ... }} bloğunu (iç içe şablonlar dahil) döndürür."""
    depth, j = 0, i
    while j < len(text) - 1:
        if text[j:j + 2] == "{{":
            depth += 1
            j += 2
            continue
        if text[j:j + 2] == "}}":
            depth -= 1
            j += 2
            if depth == 0:
                return text[i:j]
            continue
        j += 1
    return text[i:]


def _results_block(text: str) -> str:
    """Sonuç matrisi içeren modül çağrısını bulur ('Sports results' ya da maç girdili 'Sports table').
    Birden çok çağrı varsa en çok maç girdisi olanı seçilir."""
    best, best_n = None, 0
    for m in re.finditer(r"\{\{\s*#invoke:\s*[Ss]ports (?:results|table)", text):
        blk = _balanced(text, m.start())
        n = len(re.findall(r"\|\s*match_[^=|]+=", blk))
        if n > best_n:
            best, best_n = blk, n
    if best is None:
        raise ValueError("Sonuç matrisi bulunamadı")
    return best


def transcluded_tables(text: str) -> list[str]:
    """Sayfanın çağırdığı '{{2026–27 X table|...}}' türü şablon adları (sonuç matrisi orada olabilir)."""
    out = []
    for m in re.finditer(r"\{\{\s*(\d{4}–\d{2}[^|{}]*?(?:table|results))\s*(?:\||\}\})", text):
        name = m.group(1).strip()
        if name not in out:
            out.append(name)
    return out


def _split_params(blk: str) -> dict:
    params, cur, depth, k = [], "", 0, 0
    while k < len(blk):
        two = blk[k:k + 2]
        if two in ("{{", "[["):
            depth += 1
            cur += two
            k += 2
            continue
        if two in ("}}", "]]"):
            depth -= 1
            cur += two
            k += 2
            continue
        if blk[k] == "|" and depth == 1:
            params.append(cur)
            cur = ""
        else:
            cur += blk[k]
        k += 1
    params.append(cur)
    kv = {}
    for p in params:
        if "=" in p:
            a, b = p.split("=", 1)
            kv[a.strip().lower()] = b.strip()
    return kv


MONTHS_EN = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                             "august", "september", "october", "november", "december"])}


def _fb_date(v: str) -> str | None:
    m = re.search(r"\{\{\s*(?:start date|dts)\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})", v, re.I)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    v = _clean(re.sub(r"\{\{[^{}]*\}\}", " ", v))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", v)
    if m and m.group(2).lower() in MONTHS_EN:
        return f"{int(m.group(3)):04d}-{MONTHS_EN[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", v)
    if m and m.group(1).lower() in MONTHS_EN:
        return f"{int(m.group(3)):04d}-{MONTHS_EN[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    return None


def _fb_cc(v: str) -> str | None:
    m = re.search(r"\{\{\s*(?:fbaicon|fbicon|flagicon|fb)\s*\|\s*([A-Z]{3})", v or "", re.I)
    return m.group(1).upper() if m else None


def _fb_team(v: str) -> tuple[str, str]:
    """(görünen ad, bağlantı hedefi)"""
    v = re.sub(r"<!--.*?-->", "", v, flags=re.S)
    v = re.sub(r"\{\{\s*(?:fbaicon|fbicon|flagicon|fb|flag)[^{}]*\}\}", " ", v, flags=re.I)
    v = re.sub(r"\{\{[^{}]*\}\}", " ", v)
    m = re.search(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]", v)
    target = m.group(1).strip() if m else ""
    shown = _clean(v).replace("\'\'\'", "").replace("\'\'", "")
    shown = re.sub(r"\((?:\d+|[A-Z]{1,4}\d?)\)", " ", shown)  # (5) lig seviyesi / (GRE) notları
    shown = re.sub(r"\s+", " ", shown).strip()
    return shown, target or shown


RE_GOAL_TPL = re.compile(r"\{\{\s*goal\s*\|([^{}]*)\}\}", re.I)
RE_MINUTE = re.compile(r"^\s*(\d{1,3})(?:\s*\+\s*(\d{1,2}))?\s*'?\s*$")


def _fb_goals(v: str) -> list[dict] | None:
    out = []
    for g in RE_GOAL_TPL.finditer(v or ""):
        args = [a.strip() for a in g.group(1).split("|")]
        for a in args:
            mm = RE_MINUTE.match(a)
            if mm:
                out.append({"min": int(mm.group(1)), "extra": int(mm.group(2) or 0), "pen": False, "og": False})
            elif out and a:
                low = a.lower()
                out[-1]["pen"] = out[-1]["pen"] or "pen" in low
                out[-1]["og"] = out[-1]["og"] or "o.g" in low or "own" in low
    return out


def parse_football_boxes(text: str) -> list[dict]:
    """Wikipedia maç kutuları -> maç listesi (oynanmış ya da planlanmış)."""
    out = []
    for m in re.finditer(r"\{\{\s*(?:#invoke:\s*[Ff]ootball box\s*\|\s*main|[Ff]ootball ?box(?: collapsible)?)\s*[|\n]", text):
        blk = _balanced(text, m.start())
        kv = _split_params(blk)
        d = _fb_date(kv.get("date", ""))
        if not d or "team1" not in kv or "team2" not in kv:
            continue
        h, ht_ = _fb_team(kv["team1"])
        a, at_ = _fb_team(kv["team2"])
        if not h or not a:
            continue
        tm = re.search(r"(\d{1,2})[:.](\d{2})", _clean(kv.get("time", "")))
        sc_raw = kv.get("score", "")
        sc = _clean(re.sub(r"\{\{\s*score link\s*\|[^|}]*\|([^}]*)\}\}", r"\1", sc_raw))
        sc = re.sub(r"\{\{[^{}]*\}\}", " ", sc)
        ms = re.search(r"(\d+)\s*[–−\-]\s*(\d+)", sc)
        low = (sc_raw + " " + kv.get("result", "")).lower()
        rec = {"date": d, "time": f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else None,
               "home_raw": h, "away_raw": a, "home_target": ht_, "away_target": at_,
               "home_cc": _fb_cc(kv["team1"]), "away_cc": _fb_cc(kv["team2"]),
               "hg": None, "ag": None, "hthg": None, "htag": None, "goals": None, "pens": None,
               "aet": "a.e.t" in low or "aet" in low or "extra time" in low,
               "awarded": any(w in low for w in ("award", "forfeit", "walkover", "w/o")),
               "neutral": False}
        if ms:
            hg, ag = int(ms.group(1)), int(ms.group(2))
            g1, g2 = _fb_goals(kv.get("goals1", "")), _fb_goals(kv.get("goals2", ""))
            complete = len(g1) == hg and len(g2) == ag
            if rec["aet"]:
                # uzatma: 90 dakikalık skor yalnızca gol dakikaları eksiksizse bilinir
                if complete and all(g["min"] <= 120 for g in g1 + g2):
                    reg1 = [g for g in g1 if g["min"] <= 90]
                    reg2 = [g for g in g2 if g["min"] <= 90]
                    hg, ag, g1, g2 = len(reg1), len(reg2), reg1, reg2
                else:
                    hg = ag = None
            if hg is not None:
                rec["hg"], rec["ag"] = hg, ag
                if complete:
                    goals = [{"min": g["min"], "extra": g["extra"], "team": "H", "pen": g["pen"]} for g in g1] + \
                            [{"min": g["min"], "extra": g["extra"], "team": "A", "pen": g["pen"]} for g in g2]
                    goals.sort(key=lambda g: (g["min"], g["extra"]))
                    rec["goals"] = goals
                    rec["hthg"] = sum(1 for g in goals if g["team"] == "H" and g["min"] <= 45)
                    rec["htag"] = sum(1 for g in goals if g["team"] == "A" and g["min"] <= 45)
                    rec["pens"] = sum(1 for g in goals if g["pen"])
            elif not rec["aet"]:
                pass
        out.append(rec)
    return out


def parse_results_matrix(text: str) -> dict:
    blk = _results_block(text)
    # parametreleri üst düzey '|' ile böl (iç içe {{ }} ve [[ ]] içindekiler hariç)
    params, cur, depth = [], "", 0
    k = 0
    while k < len(blk):
        two = blk[k:k + 2]
        if two in ("{{", "[["):
            depth += 1
            cur += two
            k += 2
            continue
        if two in ("}}", "]]"):
            depth -= 1
            cur += two
            k += 2
            continue
        if blk[k] == "|" and depth == 1:
            params.append(cur)
            cur = ""
        else:
            cur += blk[k]
        k += 1
    params.append(cur)
    kv = {}
    for p in params:
        if "=" in p:
            a, b = p.split("=", 1)
            kv[a.strip()] = b.strip()
    update = _clean(kv.get("update", ""))
    codes = {}
    for key, val in kv.items():
        if key.startswith("name_"):
            code = key[5:]
            raw = val
            m = re.search(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]", raw)
            target, shown = (m.group(1), m.group(2) or m.group(1)) if m else (raw, raw)
            codes[code] = {"display": _clean(shown), "target": target,
                           "key": canon(_clean(shown)), "key_target": canon(target)}
    results = []
    for key, val in kv.items():
        m = re.match(r"match_(.+?)_(.+)$", key)
        if not m or m.group(1) not in codes or m.group(2) not in codes:
            continue
        raw = val
        v = _clean(raw)
        ms = RE_SCORE.match(v)
        if not ms:
            continue
        flag = raw.lower()
        results.append({
            "home_code": m.group(1), "away_code": m.group(2),
            "hg": int(ms.group(1)), "ag": int(ms.group(2)),
            "awarded": any(w in flag for w in ("award", "forfeit", "hükmen", "walkover")),
        })
    return {"update": update, "teams": codes, "results": results}
