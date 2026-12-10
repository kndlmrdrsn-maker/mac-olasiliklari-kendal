"""Şifreli yayın: doğru şifre çözer, yanlış şifre ve değiştirilmiş yol çözemez, yol adları görünmez."""
import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from engine import protect as P


def test_roundtrip_and_wrong_password(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ITER", 1000)
    src = tmp_path / "s"
    (src / "data").mkdir(parents=True)
    (src / "index.html").write_text("<h1>gizli</h1>", encoding="utf-8")
    (src / "data" / "x.json").write_text('{"a": 1}', encoding="utf-8")
    out = tmp_path / "o"
    salt = bytes(16)
    assert P.protect(src, out, "dogru-sifre-123", salt, "/depo/") == 2
    enc, mac = P.keys("dogru-sifre-123", salt)
    blob = (out / "c" / P.blob_name(mac, "data/x.json")).read_bytes()
    assert AESGCM(enc).decrypt(blob[:12], blob[12:], b"data/x.json") == b'{"a": 1}'
    with pytest.raises(InvalidTag):
        AESGCM(enc).decrypt(blob[:12], blob[12:], b"index.html")  # başka yola taşınamaz
    wrong, _ = P.keys("yanlis-sifre-123", salt)
    with pytest.raises(InvalidTag):
        AESGCM(wrong).decrypt(blob[:12], blob[12:], b"data/x.json")
    served = "".join(f.read_text(encoding="utf-8", errors="ignore") for f in out.rglob("*") if f.is_file())
    assert "gizli" not in served and "x.json" not in served
    assert '"base": "/depo/"' in (out / "index.html").read_text(encoding="utf-8")


def test_site_base():
    assert P.site_base("ad/ad.github.io") == "/"
    assert P.site_base("ad/mac") == "/mac/"
