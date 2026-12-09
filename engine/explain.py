"""Sayısal sonuçlardan kurala dayalı kısa Türkçe açıklama (LLM kullanılmaz)."""
from __future__ import annotations


def pct(x: float) -> str:
    return f"%{round(100 * x):d}"


def _num(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _ord(n: int) -> str:
    return f"{n}."


def describe(home: str, away: str, mk: dict, ctx: dict) -> list[str]:
    """ctx: {'elo_rank': (h, a, n), 'att_rank':(h,a), 'def_rank':(h,a), 'form': (str,str),
             'newcomer': (bool,bool), 'h2h': str|None, 'stale_days': int, 'date_approx_share': float}"""
    p = mk["1x2"]
    H, D, A = p["H"], p["D"], p["A"]
    out = []
    fav, fp = (home, H) if H >= A else (away, A)
    gap = abs(H - A)
    if gap < 0.08:
        out.append(f"Dengeli bir maç bekleniyor: {home} {pct(H)}, beraberlik {pct(D)}, {away} {pct(A)}.")
    elif fp >= 0.6:
        out.append(f"{fav} açık favori ({pct(fp)}). Beraberlik {pct(D)}, diğer taraf {pct(min(H, A))}.")
    else:
        out.append(f"{fav} hafif önde ({pct(fp)}); beraberlik {pct(D)}, {home if fav == away else away} {pct(min(H, A))}.")
    xg = mk["xg"]
    top = mk["scores"][0]
    tot = xg["H"] + xg["A"]
    tempo = "golü bol" if tot >= 3.0 else ("düşük skorlu" if tot <= 2.2 else "orta tempolu")
    out.append(f"Beklenen goller {home} {_num(xg['H'])} – {_num(xg['A'])} {away}; {tempo} bir maç öngörülüyor. "
               f"En olası skor {top['h']}-{top['a']} ({pct(top['p'])}), ancak tek bir skorun olasılığı düşüktür.")
    o25 = mk["ou"]["2.5"]["over"]
    bt = mk["btts"]["yes"]
    out.append(f"2,5 üst {pct(o25)}, karşılıklı gol {pct(bt)}.")
    cu = ctx.get("cup")
    if cu:
        lg = lambda n: f" ({n})" if n else ""
        out.append(f"Ligler arası güç puanı (tüm kulüp maçlarından): {home}{lg(cu.get('lh_name'))} {cu['Rh']:.0f}, "
                   f"{away}{lg(cu.get('la_name'))} {cu['Ra']:.0f}. Liglerin göreli gücü yalnızca birbirleriyle oynanan maçlardan öğrenilir.")
    er = ctx.get("elo_rank")
    if er:
        out.append(f"Güç sıralamasında (Elo) {home} {_ord(er[0])}, {away} {_ord(er[1])} sırada ({er[2]} takım).")
    f = ctx.get("form")
    if f and (f[0] or f[1]):
        out.append(f"Son 5 maç (G galibiyet, B beraberlik, M mağlubiyet; eskiden yeniye): {home} {f[0] or '—'}, {away} {f[1] or '—'}. "
                   "Form tek başına girdi değildir; etkisi güç tahminlerinin içinde ölçülür.")
    nc = ctx.get("newcomer") or (False, False)
    for t, flag in ((home, nc[0]), (away, nc[1])):
        if flag:
            out.append(f"{t} bu sezon lige yeni katıldı; geçmiş veri az olduğundan belirsizlik daha yüksek.")
    return out


def describe_live(home: str, away: str, mk: dict, minute: float, cur: tuple, nxt: dict) -> str:
    p = mk["1x2"]
    s = f"{int(minute)}. dakika, skor {cur[0]}-{cur[1]}. Kalan süreye göre: {home} {pct(p['H'])}, beraberlik {pct(p['D'])}, {away} {pct(p['A'])}. "
    s += f"Bir sonraki golü {home} atar {pct(nxt['H'])}, {away} atar {pct(nxt['A'])}, başka gol olmaz {pct(nxt['none'])}."
    return s
