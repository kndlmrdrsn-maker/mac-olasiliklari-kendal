"""İzinli kaynaklara anahtarsız, sınırlı ve koşullu HTTP erişimi."""
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from random import uniform
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 20 * 1024 * 1024
HOSTS = {
    "openfootball": "raw.githubusercontent.com",
    "international-results": "raw.githubusercontent.com",
    "statsbomb": "raw.githubusercontent.com",
    "openligadb": "api.openligadb.de",
}
USER_AGENT = "FutbolVeriMotoru/1.0 (low-frequency public football data archive)"


class AccessError(RuntimeError):
    def __init__(self, kind, message, status=None, hold=0):
        super().__init__(message)
        self.kind, self.status, self.hold = kind, status, hold


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AccessError("redirect", f"Beklenmeyen HTTP yönlendirmesi ({code})", code, 86400)


@dataclass
class Reply:
    status: int
    body: bytes | None
    etag: str | None
    last_modified: str | None


def check_body(body, mime, status=200):
    """Hata ve doğrulama yanıtları hiçbir ayrıştırıcıya ulaşmaz."""
    head = body[:16384].lstrip().lower()
    if b"<html" in head or head.startswith((b"<!doctype", b"<?xml")) or "text/html" in mime.lower():
        if any(token in head for token in (
            b"captcha", b"cf-chl", b"just a moment", b"verify you are human",
            b"access denied", b"bot challenge", b"ip blocked", b"request blocked",
        )):
            raise AccessError("blocked", "Bot doğrulaması, CAPTCHA veya erişim engeli", status, 86400)
        raise AccessError("unexpected_html", "Veri yerine HTML/XML yanıtı", status)
    if not body:
        raise AccessError("empty", "Boş yanıt", status)
    if head.startswith(b"{") and (
        b'"error"' in head[:120] or b'"message"' in head[:100]
    ) and any(x in head[:8192] for x in (b"forbidden", b"rate limit", b"access denied", b"captcha")):
        raise AccessError("blocked", "Veri yerine erişim hata nesnesi", status, 86400)


def retry_after(value, fallback=3600):
    try:
        return max(1, int(value))
    except (ValueError, TypeError):
        try:
            return max(1, int((parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()))
        except (ValueError, TypeError, OverflowError):
            return fallback


class Transport:
    def __init__(self):
        self.opener = build_opener(NoRedirect())
        self.host_start = {}

    def fetch(self, feed, etag=None, last_modified=None):
        url = urlsplit(feed.url)
        if (url.scheme != "https" or url.netloc != HOSTS.get(feed.provider)
                or url.username or url.password or url.fragment):
            raise AccessError("policy", "Onaylı kaynak ana makinesi dışında istek")
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json,text/plain,text/csv,*/*;q=0.1"}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        attempts = 1 if feed.provider == "openligadb" else 3
        for attempt in range(attempts):
            spacing = (1.1 if feed.provider == "openligadb" else 0.7) + uniform(0.05, 0.2)
            sleep(max(0, self.host_start.get(url.netloc, 0) + spacing - monotonic()))
            self.host_start[url.netloc] = monotonic()
            try:
                with self.opener.open(Request(feed.url, headers=headers), timeout=30) as response:
                    body = response.read(MAX_BYTES + 1)
                    if len(body) > MAX_BYTES:
                        raise AccessError("size", "Yanıt boyutu sınırı aşıldı", response.status)
                    if response.status != 200:
                        raise AccessError("http", f"Beklenmeyen HTTP {response.status}", response.status)
                    check_body(body, response.headers.get("Content-Type", ""), response.status)
                    return Reply(response.status, body, response.headers.get("ETag"),
                                 response.headers.get("Last-Modified"))
            except HTTPError as error:
                if error.code == 304:
                    return Reply(304, None, error.headers.get("ETag"), error.headers.get("Last-Modified"))
                if error.code in (401, 403, 407, 418, 451):
                    raise AccessError("blocked", f"HTTP {error.code}: erişim durduruldu", error.code,
                                      max(86400, retry_after(error.headers.get("Retry-After")))) from error
                if error.code == 429:
                    raise AccessError("rate_limited", "HTTP 429: kaynak kota beklemesinde", 429,
                                      retry_after(error.headers.get("Retry-After"))) from error
                if error.code not in (408, 500, 502, 503, 504) or attempt == attempts - 1:
                    raise AccessError("http", f"HTTP {error.code}", error.code) from error
                if error.headers.get("Retry-After"):
                    raise AccessError("temporary", f"HTTP {error.code}: sunucu bekleme istedi", error.code,
                                      retry_after(error.headers["Retry-After"])) from error
            except (URLError, OSError, TimeoutError, IncompleteRead) as error:
                if attempt == attempts - 1:
                    raise AccessError("network", f"Bağlantı hatası: {error}") from error
            sleep(2 ** attempt + uniform(0.15, 0.60))
        raise AssertionError("İstek döngüsü sonuç vermedi")
