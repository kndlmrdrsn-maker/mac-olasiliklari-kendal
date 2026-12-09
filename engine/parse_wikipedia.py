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


def _results_block(text: str) -> str:
    i = text.find("{{#invoke:sports results")
    if i < 0:
        i = text.find("{{#invoke:Sports results")
    if i < 0:
        raise ValueError("Sonuç matrisi bulunamadı")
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
