"""Lig, kupa ve kaynak yapılandırması.

Bir yarışmanın sitede yayımlanması için kayıtta bulunması YETMEZ: build sırasında
veri kalite kontrollerini, veri tazeliği kapısını ve kronolojik sınav eşiğini
geçmelidir (bkz. build.py). Geçemeyenler "Kapsam" sayfasında gerekçesiyle listelenir.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
GIT_DIR = RAW_DIR / "git"
STATE_DIR = ROOT / "data" / "state"
SITE_DIR = ROOT / "site"
SITE_DATA_DIR = SITE_DIR / "data"
REPORTS_DIR = ROOT / "docs" / "raporlar"

USER_AGENT = "FOAM-football-probability-engine/2.0 (non-commercial research; low-frequency batch)"
WIKI_API = "https://en.wikipedia.org/w/api.php"

CURRENT_SEASON = "2026-27"

# Açık lisanslı git depoları (sığ klon; API hız sınırına takılmaz)
REPOS = {
    "europe": "https://github.com/openfootball/europe.git",
    "england": "https://github.com/openfootball/england.git",
    "deutschland": "https://github.com/openfootball/deutschland.git",
    "espana": "https://github.com/openfootball/espana.git",
    "italy": "https://github.com/openfootball/italy.git",
    "austria": "https://github.com/openfootball/austria.git",
    "belgium": "https://github.com/openfootball/belgium.git",
    "world": "https://github.com/openfootball/world.git",
    "south-america": "https://github.com/openfootball/south-america.git",
    "champions-league": "https://github.com/openfootball/champions-league.git",
    "intl_results": "https://github.com/martj42/international_results.git",
    "intl_women": "https://github.com/martj42/womens-international-results.git",
}
REPO_LICENSE = {k: "CC0-1.0 (kamu malı)" for k in REPOS}

# Lig kaydı. pattern: depo içindeki sezon dosyası kalıbı ({s} = 2025-26 biçiminde sezon).
# wiki: güncel sezon sonuçlarının tamamlandığı Wikipedia sayfasının sezonsuz adı.
LEAGUES = {
    "tr1": dict(name="Süper Lig", country="Türkiye", tier=1, tz="Europe/Istanbul", repo="europe", pattern="turkey/{s}_tr1.txt", wiki="Süper Lig"),
    "en1": dict(name="Premier League", country="İngiltere", tier=1, tz="Europe/London", repo="england", pattern="{s}/1-premierleague.txt", wiki="Premier League"),
    "en2": dict(name="Championship", country="İngiltere", tier=2, tz="Europe/London", repo="england", pattern="{s}/2-championship.txt", wiki="EFL Championship"),
    "de1": dict(name="Bundesliga", country="Almanya", tier=1, tz="Europe/Berlin", repo="deutschland", pattern="{s}/1-bundesliga.txt", wiki="Bundesliga"),
    "de2": dict(name="2. Bundesliga", country="Almanya", tier=2, tz="Europe/Berlin", repo="deutschland", pattern="openliga/{s}_de.2.txt", wiki="2. Bundesliga"),
    "es1": dict(name="La Liga", country="İspanya", tier=1, tz="Europe/Madrid", repo="espana", pattern="{s}/1-liga.txt", wiki="La Liga"),
    "es2": dict(name="Segunda División", country="İspanya", tier=2, tz="Europe/Madrid", repo="espana", pattern="{s}/2-liga2.txt", wiki="Segunda División"),
    "it1": dict(name="Serie A", country="İtalya", tier=1, tz="Europe/Rome", repo="italy", pattern="{s}/1-seriea.txt", wiki="Serie A"),
    "it2": dict(name="Serie B", country="İtalya", tier=2, tz="Europe/Rome", repo="italy", pattern="{s}/2-serieb.txt", wiki="Serie B"),
    "fr1": dict(name="Ligue 1", country="Fransa", tier=1, tz="Europe/Paris", repo="europe", pattern="france/{s}_fr1.txt", wiki="Ligue 1"),
    "fr2": dict(name="Ligue 2", country="Fransa", tier=2, tz="Europe/Paris", repo="europe", pattern="france/{s}_fr2.txt", wiki="Ligue 2"),
    "nl1": dict(name="Eredivisie", country="Hollanda", tier=1, tz="Europe/Amsterdam", repo="europe", pattern="netherlands/{s}_nl1.txt", wiki="Eredivisie"),
    "pt1": dict(name="Primeira Liga", country="Portekiz", tier=1, tz="Europe/Lisbon", repo="europe", pattern="portugal/{s}_pt1.txt", wiki="Primeira Liga"),
    "gr1": dict(name="Super League", country="Yunanistan", tier=1, tz="Europe/Athens", repo="europe", pattern="greece/{s}_gr1.txt", wiki="Super League Greece"),
    "sco1": dict(name="Premiership", country="İskoçya", tier=1, tz="Europe/London", repo="europe", pattern="scotland/{s}_sco1.txt", wiki="Scottish Premiership"),
    "cz1": dict(name="1. Lig", country="Çekya", tier=1, tz="Europe/Prague", repo="europe", pattern="czech-republic/{s}_cz1.txt", wiki="Czech First League"),
    "ch1": dict(name="Super League", country="İsviçre", tier=1, tz="Europe/Zurich", repo="europe", pattern="switzerland/{s}_ch1.txt", wiki="Swiss Super League"),
    "at1": dict(name="Bundesliga", country="Avusturya", tier=1, tz="Europe/Vienna", repo="austria", pattern="{s}/1-bundesliga.txt", wiki="Austrian Football Bundesliga"),
    "be1": dict(name="Pro League", country="Belçika", tier=1, tz="Europe/Brussels", repo="belgium", pattern="{s}/be1.txt", wiki="Belgian Pro League"),
}

# Kupalar: Wikipedia maç kutularından (tarih, saat, skor, gol dakikaları) okunur.
# Tahmin, tüm kulüp maçlarından kurulan küresel kulüp modeliyle yapılır.
CUPS = {
    "ucl": dict(name="UEFA Şampiyonlar Ligi", country="Avrupa", tz="Europe/Paris",
                pages=["{y} UEFA Champions League league phase", "{y} UEFA Champions League knockout phase",
                       "{y} UEFA Champions League qualifying phase and play-off round"]),
    "uel": dict(name="UEFA Avrupa Ligi", country="Avrupa", tz="Europe/Paris",
                pages=["{y} UEFA Europa League league phase", "{y} UEFA Europa League knockout phase",
                       "{y} UEFA Europa League qualifying phase and play-off round"]),
    "uecl": dict(name="UEFA Konferans Ligi", country="Avrupa", tz="Europe/Paris",
                 pages=["{y} UEFA Conference League league phase", "{y} UEFA Conference League knockout phase",
                        "{y} UEFA Conference League qualifying phase and play-off round"]),
    "trcup": dict(name="Türkiye Kupası", country="Türkiye", tz="Europe/Istanbul", pages=["{y} Turkish Cup"]),
    "facup": dict(name="FA Cup", country="İngiltere", tz="Europe/London", pages=["{y} FA Cup"]),
    "eflcup": dict(name="EFL Cup", country="İngiltere", tz="Europe/London", pages=["{y} EFL Cup"]),
    "decup": dict(name="DFB-Pokal", country="Almanya", tz="Europe/Berlin", pages=["{y} DFB-Pokal"]),
    "escup": dict(name="Copa del Rey", country="İspanya", tz="Europe/Madrid", pages=["{y} Copa del Rey"]),
    "itcup": dict(name="Coppa Italia", country="İtalya", tz="Europe/Rome", pages=["{y} Coppa Italia"]),
    "frcup": dict(name="Coupe de France", country="Fransa", tz="Europe/Paris", pages=["{y} Coupe de France"]),
    "nlcup": dict(name="KNVB Kupası", country="Hollanda", tz="Europe/Amsterdam", pages=["{y} KNVB Cup"]),
    "ptcup": dict(name="Portekiz Kupası", country="Portekiz", tz="Europe/Lisbon", pages=["{y} Taça de Portugal"]),
}
CUP_SEASONS = ["2024-25", "2025-26", "2026-27"]
EURO_OF_FIRST = "2018-19"   # OpenFootball Avrupa kupası arşivi (ülke kodlu, devre skorlu)

# Avrupa kupalarında kullanılan ülke kodları -> kapsadığımız ülke adları
CC_COUNTRY = {"ENG": "İngiltere", "GER": "Almanya", "ESP": "İspanya", "ITA": "İtalya", "FRA": "Fransa",
              "NED": "Hollanda", "POR": "Portekiz", "TUR": "Türkiye", "GRE": "Yunanistan", "SCO": "İskoçya",
              "CZE": "Çekya", "SUI": "İsviçre", "AUT": "Avusturya", "BEL": "Belçika"}

# OpenFootball klasör adı -> Türkçe ülke adı (kapsam taraması için)
COUNTRY_TR = {
    "albania": "Arnavutluk", "andorra": "Andorra", "armenia": "Ermenistan", "azerbaijan": "Azerbaycan",
    "belarus": "Belarus", "bosnia-herzegovina": "Bosna-Hersek", "bulgaria": "Bulgaristan", "croatia": "Hırvatistan",
    "cyprus": "Kıbrıs", "czech-republic": "Çekya", "denmark": "Danimarka", "estonia": "Estonya",
    "faroe-islands": "Faroe Adaları", "finland": "Finlandiya", "france": "Fransa", "georgia": "Gürcistan",
    "gibraltar": "Cebelitarık", "greece": "Yunanistan", "hungary": "Macaristan", "iceland": "İzlanda",
    "ireland": "İrlanda", "kosovo": "Kosova", "latvia": "Letonya", "liechtenstein": "Lihtenştayn",
    "lithuania": "Litvanya", "luxembourg": "Lüksemburg", "malta": "Malta", "moldova": "Moldova",
    "montenegro": "Karadağ", "netherlands": "Hollanda", "north-macedonia": "Kuzey Makedonya",
    "northern-ireland": "Kuzey İrlanda", "norway": "Norveç", "poland": "Polonya", "portugal": "Portekiz",
    "romania": "Romanya", "russia": "Rusya", "san-marino": "San Marino", "scotland": "İskoçya",
    "serbia": "Sırbistan", "slovakia": "Slovakya", "slovenia": "Slovenya", "sweden": "İsveç",
    "switzerland": "İsviçre", "turkey": "Türkiye", "ukraine": "Ukrayna", "wales": "Galler",
    "england": "İngiltere", "deutschland": "Almanya", "espana": "İspanya", "italy": "İtalya",
    "austria": "Avusturya", "belgium": "Belçika", "argentina": "Arjantin", "brazil": "Brezilya",
    "colombia": "Kolombiya", "ecuador": "Ekvador", "paraguay": "Paraguay", "algeria": "Cezayir",
    "egypt": "Mısır", "ghana": "Gana", "kenya": "Kenya", "malawi": "Malavi", "morocco": "Fas",
    "nigeria": "Nijerya", "rwanda": "Ruanda", "senegal": "Senegal", "south-africa": "Güney Afrika",
    "tanzania": "Tanzanya", "uganda": "Uganda", "zambia": "Zambiya", "zimbabwe": "Zimbabve",
    "china": "Çin", "japan": "Japonya", "kazakhstan": "Kazakistan", "costa-rica": "Kosta Rika",
    "israel": "İsrail", "saudi-arabia": "Suudi Arabistan", "mexico": "Meksika",
    "major-league-soccer": "ABD/Kanada", "australia": "Avustralya",
}


def wiki_page(league: str, season: str) -> str:
    """'2025-26' -> '2025–26 Süper Lig'"""
    return f"{season[:4]}–{season[5:7]} {LEAGUES[league]['wiki']}"


def season_dash(season: str) -> str:
    return f"{season[:4]}–{season[5:7]}"
