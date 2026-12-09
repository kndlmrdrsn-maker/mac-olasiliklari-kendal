"""Merkezî, önbellekli veri alımı.

Her kaynak dosyası data/raw altına yazılır; yanına alım zamanı ve (varsa)
kaynağın kendi son güncelleme zamanı .meta.json olarak kaydedilir. Kullanıcı
istekleri hiçbir zaman kaynağa gitmez: site yalnızca build çıktısını okur.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .config import (OPENFOOTBALL_COMMITS, OPENFOOTBALL_RAW, OPENFOOTBALL_TREE_URL,
                     RAW_DIR, USER_AGENT, WIKI_API)


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _get(url: str, timeout: int = 40, retries: int = 5) -> bytes:
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            wait = 5 * (i + 1)
            if e.code == 429:  # hız sınırı: sunucunun istediği kadar bekle
                try:
                    wait = max(wait, int(e.headers.get("Retry-After", wait)))
                except ValueError:
                    pass
            elif 400 <= e.code < 500:
                break
            time.sleep(min(wait, 60))
        except Exception as e:  # ağ hatası: bekleyip tekrar dene
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"İndirilemedi: {url} ({last})")


def _write(path: Path, data: bytes, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.with_suffix(path.suffix + ".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def read_meta(path: Path) -> dict:
    p = path.with_suffix(path.suffix + ".meta.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def openfootball_files(folder: str, code: str, offline: bool = False) -> list[Path]:
    """İlgili ligin tüm sezon dosyalarını indirir (offline=True ise önbelleği kullanır)."""
    base = RAW_DIR / "openfootball" / folder
    if offline:
        return sorted(p for p in base.glob(f"*_{code}.txt"))
    tree = json.loads(_get(OPENFOOTBALL_TREE_URL))
    paths = sorted(x["path"] for x in tree["tree"]
                   if x["path"].startswith(folder + "/") and x["path"].endswith(f"_{code}.txt"))
    out = []
    for p in paths:
        data = _get(OPENFOOTBALL_RAW + p)
        meta = {"source": "openfootball/europe", "url": OPENFOOTBALL_RAW + p,
                "license": "CC0-1.0 (public domain)", "fetched_at": utcnow_iso()}
        try:
            c = json.loads(_get(OPENFOOTBALL_COMMITS + urllib.parse.quote(p)))
            if c:
                meta["source_updated_at"] = c[0]["commit"]["committer"]["date"]
        except Exception:
            pass
        dest = base / Path(p).name
        _write(dest, data, meta)
        out.append(dest)
    return out


def wikipedia_wikitext(page: str, league: str, season: str, offline: bool = False) -> Path:
    dest = RAW_DIR / "wikipedia" / f"{league}_{season}.wikitext"
    if offline:
        return dest
    time.sleep(2)  # Wikimedia API'ye nazik davran: ardışık istekler arasında bekle
    q = urllib.parse.urlencode({"action": "parse", "page": page, "prop": "wikitext|revid",
                                "format": "json", "formatversion": "2"})
    d = json.loads(_get(f"{WIKI_API}?{q}"))
    if "parse" not in d:
        raise RuntimeError(f"Wikipedia sayfası okunamadı: {page}: {d.get('error')}")
    rev = d["parse"].get("revid")
    ts = None
    try:  # revizyon zamanı = kaynağın kendi güncelleme zamanı
        q2 = urllib.parse.urlencode({"action": "query", "prop": "revisions", "revids": rev,
                                     "rvprop": "timestamp", "format": "json", "formatversion": "2"})
        r = json.loads(_get(f"{WIKI_API}?{q2}"))
        ts = r["query"]["pages"][0]["revisions"][0]["timestamp"]
    except Exception:
        pass
    meta = {"source": "Wikipedia (en)", "page": page, "revid": rev,
            "url": "https://en.wikipedia.org/w/index.php?oldid=%s" % rev,
            "license": "CC BY-SA 4.0 (metin); maç sonuçları olgusal veridir",
            "fetched_at": utcnow_iso(), "source_updated_at": ts}
    _write(dest, d["parse"]["wikitext"].encode("utf-8"), meta)
    return dest
