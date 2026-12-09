"""İzinli bir kaynaktan alınmış yerel HTML veya tarayıcı DOM çıktısında JSON-LD denetimi."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path

from transport import AccessError, check_body


class StructuredPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.buffer = None
        self.blocks = []

    def handle_starttag(self, name, attrs):
        attrs = dict(attrs)
        if name == "script" and (attrs.get("type") or "").lower() == "application/ld+json":
            self.buffer = []

    def handle_data(self, data):
        if self.buffer is not None:
            self.buffer.append(data)

    def handle_endtag(self, name):
        if name == "script" and self.buffer is not None:
            self.blocks.append(json.loads("".join(self.buffer)))
            self.buffer = None


def events_from_page(html):
    try:
        check_body(html.encode(), "text/html")
    except AccessError as error:
        # Bilinen bir erişim engelini veya boş dosyayı geçerli HTML olarak işleme.
        if error.kind != "unexpected_html":
            raise
    parser = StructuredPage()
    parser.feed(html)
    parser.close()
    if parser.buffer is not None:
        raise ValueError("Eksik JSON-LD bloğu")
    stack, events = list(reversed(parser.blocks)), []
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(reversed(node))
        elif isinstance(node, dict):
            types = node.get("@type", [])
            types = [types] if isinstance(types, str) else types
            if isinstance(types, list) and any(str(t).rsplit("/", 1)[-1] == "SportsEvent" for t in types):
                if not node.get("startDate") or not (node.get("homeTeam") and node.get("awayTeam")):
                    raise ValueError("SportsEvent başlangıç veya takım alanları eksik")
                events.append(node)
            if "@graph" in node:
                stack.append(node["@graph"])
    if not events:
        raise ValueError("SportsEvent JSON-LD bulunamadı; sayfa biçimi değişmiş veya veri erişilebilir değil")
    return events


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="İzinli yerel HTML veya kaydedilmiş DOM dosyası")
    args = parser.parse_args()
    try:
        print(json.dumps(events_from_page(args.html.read_text(encoding="utf-8-sig")), ensure_ascii=True))
    except (OSError, ValueError, AccessError) as error:
        parser.exit(2, f"{error}\n")
