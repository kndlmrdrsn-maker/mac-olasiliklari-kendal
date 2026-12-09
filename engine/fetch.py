"""Merkezî, önbellekli veri alımı.

Her kaynak dosyası data/raw altına yazılır; yanına alım zamanı ve (varsa)
kaynağın kendi son güncelleme zamanı .meta.json olarak kaydedilir. Kullanıcı
istekleri hiçbir zaman kaynağa gitmez: site yalnızca build çıktısını okur.
"""
from __future__ import annotations

import json
import subprocess
import time
import urllib.parse
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .config import CURRENT_SEASON, GIT_DIR, RAW_DIR, REPOS, USER_AGENT, WIKI_API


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


def sync_repo(name: str, offline: bool = False) -> Path:
    """Açık lisanslı veri deposunu sığ klonlar / günceller (offline=True: yereldekini kullanır)."""
    d = GIT_DIR / name
    if offline:
        if not d.exists():
            raise RuntimeError(f"Yerel kopya yok: {name}")
        return d
    d.parent.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        try:
            if (d / ".git").exists():
                subprocess.run(["git", "-C", str(d), "fetch", "-q", "--depth", "1", "origin", "HEAD"], check=True, timeout=300)
                subprocess.run(["git", "-C", str(d), "reset", "-q", "--hard", "FETCH_HEAD"], check=True, timeout=120)
            else:
                subprocess.run(["git", "clone", "-q", "--depth", "1", REPOS[name], str(d)], check=True, timeout=600)
            return d
        except Exception as e:  # ağ hatası: bekleyip tekrar dene
            last = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"Depo alınamadı: {name} ({last})")


def repo_updated_at(d: Path) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(d), "log", "-1", "--format=%cI"], capture_output=True,
                              text=True, check=True).stdout.strip() or None
    except Exception:
        return None


def repo_commit(d: Path) -> str | None:
    """Kaynak sürümünü sabitlemek için deponun commit SHA'sı."""
    try:
        return subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip() or None
    except Exception:
        return None


def wikipedia_wikitext(page: str, league: str, season: str, offline: bool = False) -> Path:
    dest = RAW_DIR / "wikipedia" / f"{league}_{season}.wikitext"
    # aynı derlemede ikinci kez indirme; biten sezonların sayfaları neredeyse değişmez → 7 gün yeniden kullan
    max_age = 7 * 86400 if season < CURRENT_SEASON else 1800
    if not offline and dest.exists() and time.time() - dest.stat().st_mtime < max_age:
        return dest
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
