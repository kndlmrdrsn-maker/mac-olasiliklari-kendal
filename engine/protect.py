"""Siteyi yalnızca şifreyle açılır hâle getirir (herkese açık sunucuda yalnızca şifreli dosyalar durur).

Her dosya AES-256-GCM ile şifrelenir; dosya adları da anahtarla türetilmiş HMAC'tir (yol adları görünmez).
Anahtar = PBKDF2-SHA256(şifre, tuz, 600 000 tur). Tarayıcıda giriş sayfası anahtarı türetir, bir hizmet çalışanı
(sw.js) her isteği şifreli dosyadan çözerek sunar; böylece sitenin kendi kodu değişmeden çalışır.

Kullanım: SITE_PASSWORD=... python -m engine.protect site _protected
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parent.parent
ITER = 600_000
MIN_LEN = 12


def keys(password: str, salt: bytes) -> tuple[bytes, bytes]:
    km = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITER, dklen=64)
    return km[:32], km[32:]


def blob_name(name_key: bytes, path: str) -> str:
    return hmac.new(name_key, path.encode("utf-8"), hashlib.sha256).hexdigest()[:40]


def site_base(repo: str) -> str:
    """Yayın kök yolu: kullanıcı sitesi (ad.github.io) için "/", proje sitesi için "/depo-adı/"."""
    name = repo.split("/")[-1] if repo else ""
    return "/" if not name or name.lower().endswith(".github.io") else f"/{name}/"


def protect(src: Path, out: Path, password: str, salt: bytes, base: str = "/") -> int:
    enc_key, name_key = keys(password, salt)
    aes = AESGCM(enc_key)
    if out.exists():
        shutil.rmtree(out)
    (out / "c").mkdir(parents=True)
    n = 0
    for f in sorted(src.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(src).as_posix()
        iv = os.urandom(12)
        (out / "c" / blob_name(name_key, rel)).write_bytes(iv + aes.encrypt(iv, f.read_bytes(), rel.encode("utf-8")))
        n += 1
    tpl = Path(__file__).with_name("protect_assets")
    cfg = json.dumps({"salt": salt.hex(), "iter": ITER, "base": base})
    (out / "index.html").write_text((tpl / "giris.html").read_text(encoding="utf-8").replace("__CFG__", cfg), encoding="utf-8")
    (out / "404.html").write_text((out / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
    shutil.copy(tpl / "sw.js", out / "sw.js")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    return n


def main(argv: list[str]) -> int:
    src, out = Path(argv[0]), Path(argv[1])
    pw = os.environ.get("SITE_PASSWORD", "")
    if len(pw) < MIN_LEN:
        print(f"SITE_PASSWORD tanımlı değil ya da {MIN_LEN} karakterden kısa: şifreli yayın yapılmadı", file=sys.stderr)
        return 1
    salt = bytes.fromhex((ROOT / "site_salt.txt").read_text(encoding="utf-8").strip())
    n = protect(src, out, pw, salt, site_base(os.environ.get("SITE_REPO", "")))
    print(f"şifreli yayın hazır: {n} dosya")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
