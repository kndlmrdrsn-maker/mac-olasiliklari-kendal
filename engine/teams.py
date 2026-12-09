"""Takım adı normalizasyonu: farklı kaynak/sezon yazımlarını tek anahtara indirger.

Eşleşmeyen ad build sırasında hata olarak raporlanır; sessizce yeni takım açılmaz.
"""
from __future__ import annotations

import re
import unicodedata

DROP = {"sk", "fk", "fc", "jk", "as", "a", "s", "sfk", "bb", "afc", "sc", "cd", "cf", "gd", "sbv",
        "sl", "ac", "cs", "de", "da", "e", "mke", "atiker", "aytemiz", "caykur", "medipol",
        "football", "club", "clube", "futbol", "kulubu", "sad", "sv", "bv", "vfl", "ssc", "ss", "us",
        "calcio", "ogc", "rc", "losc", "kv", "krc", "rsc", "sk", "rcd", "ud", "sd", "ca", "real club",
        "spvgg", "afc", "cfc", "&", "and", "hove", "tsg", "fsv", "sporting club"}

ALIAS = {
    # Türkiye
    "istanbul basaksehir": "basaksehir", "gazisehir gaziantep": "gaziantep", "amedspor": "amed",
    "istanbulspor": "istanbulspor", "ankaragucu": "ankaragucu", "erzurumspor": "erzurumspor",
    "bodrum": "bodrumspor", "sivasspor": "sivasspor", "demir grup sivasspor": "sivasspor",
    "akhisarspor": "akhisar belediyespor", "goztepe": "goztepe", "gaziantep": "gaziantep",
    "corum": "corum", "kocaelispor": "kocaelispor", "karagumruk": "fatih karagumruk",
    "fatih karagumruk": "fatih karagumruk", "rizespor": "rizespor", "kasimpasa": "kasimpasa",
    "genclerbirligi": "genclerbirligi", "yeni malatyaspor": "yeni malatyaspor",
    # Hollanda
    "ajax": "ajax", "az alkmaar": "az", "psv eindhoven": "psv", "feyenoord rotterdam": "feyenoord",
    "nec nijmegen": "nec", "willem ii tilburg": "willem ii", "cambuur leeuwarden": "cambuur",
    "excelsior": "excelsior", "excelsior rotterdam": "excelsior", "telstar": "telstar",
    "twente": "twente", "heracles": "heracles almelo", "almere city": "almere city",
    "go ahead eagles": "go ahead eagles", "sparta": "sparta rotterdam", "nac": "nac breda",
    "zwolle": "pec zwolle", "groningen": "groningen", "utrecht": "utrecht", "volendam": "volendam",
    "fortuna": "fortuna sittard", "heerenveen": "heerenveen", "emmen": "emmen", "vvv venlo": "vvv venlo",
    "rkc": "rkc waalwijk", "graafschap": "graafschap", "ado haag": "ado den haag",
    # Almanya / İngiltere / diğer (sezonlar ve kaynaklar arası yazım farkları)
    "borussia m gladbach": "borussia monchengladbach", "m gladbach": "borussia monchengladbach",
    "monchengladbach": "borussia monchengladbach", "bayer leverkusen": "leverkusen", "bayer": "leverkusen",
    "brighton albion": "brighton", "wolverhampton wanderers": "wolves", "wolverhampton": "wolves",
    "tottenham hotspur": "tottenham", "spurs": "tottenham", "west ham united": "west ham",
    "nottingham forest": "nottingham forest", "nott m forest": "nottingham forest",
    "manchester utd": "manchester united", "man united": "manchester united", "man city": "manchester city",
    "newcastle united": "newcastle", "atletico madrid": "atletico", "atletico de madrid": "atletico",
    "athletic bilbao": "athletic", "athletic club": "athletic", "internazionale": "inter", "inter milan": "inter",
    "milan": "milan", "paris saint germain": "psg", "paris sg": "psg", "olympique lyonnais": "lyon",
    "olympique marseille": "marseille", "olympique de marseille": "marseille", "bayern munich": "bayern munchen",
    "bayern": "bayern munchen", "1899 hoffenheim": "hoffenheim", "tsg hoffenheim": "hoffenheim",
    "mainz": "mainz", "mainz 05": "mainz", "koln": "koln", "cologne": "koln",
    # Portekiz
    "sport lisboa benfica": "benfica", "benfica": "benfica", "sporting portugal": "sporting", "sporting cp": "sporting", "sporting lisbon": "sporting",
    "sporting braga sc": "braga", "sc braga": "braga", "vitoria sc": "vitoria guimaraes", "fc porto": "porto",
    "sporting": "sporting", "sporting braga": "braga", "braga": "braga", "porto": "porto",
    "vitoria guimaraes": "vitoria guimaraes", "vitoria": "vitoria guimaraes",
    "estoril praia": "estoril", "estoril": "estoril", "gil vicente": "gil vicente",
    "estrela amadora": "estrela amadora", "estrela": "estrela amadora", "casa pia": "casa pia",
    "santa clara": "santa clara", "moreirense": "moreirense", "famalicao": "famalicao",
    "arouca": "arouca", "rio ave": "rio ave", "nacional": "nacional", "tondela": "tondela",
    "alverca": "alverca", "avs": "avs", "avs futebol": "avs", "aves": "aves", "academico viseu": "academico viseu",
    "pacos ferreira": "pacos ferreira", "portimonense": "portimonense", "farense": "farense",
    "boavista": "boavista", "chaves": "chaves", "vizela": "vizela", "maritimo": "maritimo",
    "belenenses": "belenenses", "feirense": "feirense", "vitoria setubal": "vitoria setubal",
}

DISPLAY = {
    "basaksehir": "Başakşehir", "gaziantep": "Gaziantep FK", "amed": "Amedspor", "galatasaray": "Galatasaray",
    "fenerbahce": "Fenerbahçe", "besiktas": "Beşiktaş", "trabzonspor": "Trabzonspor", "kasimpasa": "Kasımpaşa",
    "genclerbirligi": "Gençlerbirliği", "rizespor": "Rizespor", "konyaspor": "Konyaspor",
    "alanyaspor": "Alanyaspor", "erzurumspor": "Erzurumspor", "corum": "Çorum FK", "goztepe": "Göztepe",
    "samsunspor": "Samsunspor", "eyupspor": "Eyüpspor", "kocaelispor": "Kocaelispor",
    "kayserispor": "Kayserispor", "antalyaspor": "Antalyaspor", "sivasspor": "Sivasspor",
    "hatayspor": "Hatayspor", "adana demirspor": "Adana Demirspor", "bodrumspor": "Bodrum FK",
    "fatih karagumruk": "Fatih Karagümrük", "istanbulspor": "İstanbulspor", "ankaragucu": "Ankaragücü",
    "pendikspor": "Pendikspor", "yeni malatyaspor": "Yeni Malatyaspor", "denizlispor": "Denizlispor",
    "bursaspor": "Bursaspor", "akhisar belediyespor": "Akhisarspor",
    "psv": "PSV", "ajax": "Ajax", "az": "AZ", "feyenoord": "Feyenoord", "twente": "Twente",
    "groningen": "Groningen", "utrecht": "Utrecht", "heerenveen": "Heerenveen", "excelsior": "Excelsior",
    "telstar": "Telstar", "cambuur": "Cambuur", "nec": "NEC", "pec zwolle": "PEC Zwolle",
    "ado den haag": "ADO Den Haag", "willem ii": "Willem II", "volendam": "Volendam", "vitesse": "Vitesse",
    "nac breda": "NAC Breda", "heracles almelo": "Heracles", "almere city": "Almere City",
    "fortuna sittard": "Fortuna Sittard", "sparta rotterdam": "Sparta Rotterdam", "rkc waalwijk": "RKC Waalwijk",
    "academico viseu": "Académico Viseu", "nacional": "Nacional", "santa clara": "Santa Clara",
    "estrela amadora": "Estrela Amadora", "maritimo": "Marítimo", "casa pia": "Casa Pia", "alverca": "Alverca",
    "arouca": "Arouca", "famalicao": "Famalicão", "estoril": "Estoril", "gil vicente": "Gil Vicente",
    "moreirense": "Moreirense", "rio ave": "Rio Ave", "vitoria guimaraes": "Vitória SC", "tondela": "Tondela",
    "avs": "AVS", "boavista": "Boavista", "farense": "Farense", "chaves": "Chaves", "pacos ferreira": "Paços de Ferreira",
    "portimonense": "Portimonense", "vizela": "Vizela", "belenenses": "Belenenses", "aves": "Aves",
    "feirense": "Feirense", "vitoria setubal": "Vitória Setúbal",
    "benfica": "Benfica", "sporting": "Sporting CP", "porto": "Porto", "braga": "Braga",
}


def _ascii(s: str) -> str:
    s = s.replace("ı", "i").replace("İ", "I")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def canon(name: str) -> str:
    s = _ascii(name).lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [t for t in s.split() if t not in DROP and not t.isdigit()]
    key = " ".join(toks)
    return ALIAS.get(key, key)


def display(key: str, fallback: str) -> str:
    return DISPLAY.get(key, fallback)
