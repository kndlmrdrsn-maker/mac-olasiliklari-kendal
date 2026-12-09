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

# Lig kapsamı: dünyanın en önemli 15 ligi, her ülkeden yalnızca en üst lig (ölçüt: UEFA ülke sıralamasının
# üst sıraları + Avrupa dışından en güçlü lig; güncel izinli verisi olanlar). İkinci ligler kapsam dışıdır.
# Lig kaydı. pattern: depo içindeki sezon dosyası kalıbı ({s} = 2025-26 biçiminde sezon).
# wiki: güncel sezon sonuçlarının tamamlandığı Wikipedia sayfasının sezonsuz adı.
LEAGUES = {
    "tr1": dict(name="Süper Lig", country="Türkiye", tier=1, tz="Europe/Istanbul", repo="europe", pattern="turkey/{s}_tr1.txt", wiki="Süper Lig"),
    "en1": dict(name="Premier League", country="İngiltere", tier=1, tz="Europe/London", repo="england", pattern="{s}/1-premierleague.txt", wiki="Premier League"),
    "de1": dict(name="Bundesliga", country="Almanya", tier=1, tz="Europe/Berlin", repo="deutschland", pattern="{s}/1-bundesliga.txt", wiki="Bundesliga"),
    "es1": dict(name="La Liga", country="İspanya", tier=1, tz="Europe/Madrid", repo="espana", pattern="{s}/1-liga.txt", wiki="La Liga"),
    "it1": dict(name="Serie A", country="İtalya", tier=1, tz="Europe/Rome", repo="italy", pattern="{s}/1-seriea.txt", wiki="Serie A"),
    "fr1": dict(name="Ligue 1", country="Fransa", tier=1, tz="Europe/Paris", repo="europe", pattern="france/{s}_fr1.txt", wiki="Ligue 1"),
    "nl1": dict(name="Eredivisie", country="Hollanda", tier=1, tz="Europe/Amsterdam", repo="europe", pattern="netherlands/{s}_nl1.txt", wiki="Eredivisie"),
    "pt1": dict(name="Primeira Liga", country="Portekiz", tier=1, tz="Europe/Lisbon", repo="europe", pattern="portugal/{s}_pt1.txt", wiki="Primeira Liga"),
    "gr1": dict(name="Super League", country="Yunanistan", tier=1, tz="Europe/Athens", repo="europe", pattern="greece/{s}_gr1.txt", wiki="Super League Greece"),
    "sco1": dict(name="Premiership", country="İskoçya", tier=1, tz="Europe/London", repo="europe", pattern="scotland/{s}_sco1.txt", wiki="Scottish Premiership"),
    "cz1": dict(name="1. Lig", country="Çekya", tier=1, tz="Europe/Prague", repo="europe", pattern="czech-republic/{s}_cz1.txt", wiki="Czech First League"),
    "ch1": dict(name="Super League", country="İsviçre", tier=1, tz="Europe/Zurich", repo="europe", pattern="switzerland/{s}_ch1.txt", wiki="Swiss Super League"),
    "at1": dict(name="Bundesliga", country="Avusturya", tier=1, tz="Europe/Vienna", repo="austria", pattern="{s}/1-bundesliga.txt", wiki="Austrian Football Bundesliga"),
    "be1": dict(name="Pro League", country="Belçika", tier=1, tz="Europe/Brussels", repo="belgium", pattern="{s}/be1.txt", wiki="Belgian Pro League"),
    # takvim yılı sezonu: "2026" dosyası iç anahtarda "2026-27" olur
    "br1": dict(name="Série A", country="Brezilya", tier=1, tz="America/Sao_Paulo", repo="south-america", pattern="brazil/{s}_br1.txt", wiki="Campeonato Brasileiro Série A", calendar=True),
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
    "grcup": dict(name="Yunanistan Kupası", country="Yunanistan", tz="Europe/Athens", pages=["{y} Greek Football Cup"]),
    "scocup": dict(name="İskoçya Kupası", country="İskoçya", tz="Europe/London", pages=["{y} Scottish Cup"]),
    "scolc": dict(name="İskoçya Lig Kupası", country="İskoçya", tz="Europe/London", pages=["{y} Scottish League Cup"]),
    "czcup": dict(name="Çekya Kupası", country="Çekya", tz="Europe/Prague", pages=["{y} Czech Cup"]),
    "chcup": dict(name="İsviçre Kupası", country="İsviçre", tz="Europe/Zurich", pages=["{y} Swiss Cup"]),
    "atcup": dict(name="Avusturya Kupası", country="Avusturya", tz="Europe/Vienna", pages=["{y} Austrian Cup"]),
    "becup": dict(name="Belçika Kupası", country="Belçika", tz="Europe/Brussels", pages=["{y} Belgian Cup"]),
    # Kıta ve dünya kulüp turnuvaları. intl=True: takım ülkesi maç kutusundaki ülke kodundan okunur.
    # {cy} = sezonun ilk yılı (takvim yılı turnuvaları), {y2} = ikinci yılı.
    "usc": dict(name="UEFA Süper Kupa", country="Avrupa", tz="Europe/Paris", intl=True, pages=["{cy} UEFA Super Cup"]),
    "fic": dict(name="FIFA Kıtalararası Kupa", country="Dünya", tz="UTC", intl=True, pages=["{cy} FIFA Intercontinental Cup"]),
    "lib": dict(name="Copa Libertadores", country="Güney Amerika", tz="America/Sao_Paulo", intl=True,
                pages=["{cy} Copa Libertadores qualifying stages", "{cy} Copa Libertadores group stage", "{cy} Copa Libertadores final stages"]),
    "sud": dict(name="Copa Sudamericana", country="Güney Amerika", tz="America/Sao_Paulo", intl=True,
                pages=["{cy} Copa Sudamericana group stage", "{cy} Copa Sudamericana final stages"]),
    "afccl": dict(name="AFC Şampiyonlar Ligi Elit", country="Asya", tz="Asia/Riyadh", intl=True,
                  pages=["{y} AFC Champions League Elite league stage", "{y} AFC Champions League Elite knockout stage"]),
    "cafcl": dict(name="CAF Şampiyonlar Ligi", country="Afrika", tz="Africa/Cairo", intl=True,
                  pages=["{y} CAF Champions League qualifying rounds", "{y} CAF Champions League group stage", "{y} CAF Champions League knockout stage"]),
    "ccc": dict(name="CONCACAF Şampiyonlar Kupası", country="Kuzey Amerika", tz="America/Mexico_City", intl=True,
                pages=["{y2} CONCACAF Champions Cup"]),
}
# Bu turnuvalardaki takımların çoğu henüz güncel verisi olan liglerde değil: maçlar listelenir, takımların
# yeterli güncel maçı olana kadar "veri durumu" gösterilir; iki takımı da bilinmeyen maçlar modele girmez.
INTL_CLUB = {k for k, v in CUPS.items() if v.get("intl")}
CUP_SEASONS = ["2024-25", "2025-26", "2026-27"]
EURO_OF_FIRST = "2018-19"   # OpenFootball Avrupa kupası arşivi (ülke kodlu, devre skorlu)

# Avrupa kupalarında kullanılan ülke kodları -> kapsadığımız ülke adları
CC_COUNTRY = {"ENG": "İngiltere", "GER": "Almanya", "ESP": "İspanya", "ITA": "İtalya", "FRA": "Fransa",
              "NED": "Hollanda", "POR": "Portekiz", "TUR": "Türkiye", "GRE": "Yunanistan", "SCO": "İskoçya",
              "CZE": "Çekya", "SUI": "İsviçre", "AUT": "Avusturya", "BEL": "Belçika"}

FIFA_CC = {
    "ALB": "Arnavutluk", "AND": "Andorra", "ARM": "Ermenistan", "AZE": "Azerbaycan", "BLR": "Belarus",
    "BIH": "Bosna-Hersek", "BUL": "Bulgaristan", "CRO": "Hırvatistan", "CYP": "Kıbrıs", "DEN": "Danimarka",
    "EST": "Estonya", "FRO": "Faroe Adaları", "FIN": "Finlandiya", "GEO": "Gürcistan", "GIB": "Cebelitarık",
    "HUN": "Macaristan", "ISL": "İzlanda", "IRL": "İrlanda", "KOS": "Kosova", "LVA": "Letonya",
    "LIE": "Lihtenştayn", "LTU": "Litvanya", "LUX": "Lüksemburg", "MLT": "Malta", "MDA": "Moldova",
    "MNE": "Karadağ", "MKD": "Kuzey Makedonya", "NIR": "Kuzey İrlanda", "NOR": "Norveç", "POL": "Polonya",
    "ROU": "Romanya", "RUS": "Rusya", "SMR": "San Marino", "SRB": "Sırbistan", "SVK": "Slovakya",
    "SVN": "Slovenya", "SWE": "İsveç", "UKR": "Ukrayna", "WAL": "Galler", "ISR": "İsrail",
    "ARG": "Arjantin", "BRA": "Brezilya", "COL": "Kolombiya", "ECU": "Ekvador", "PAR": "Paraguay",
    "ALG": "Cezayir", "EGY": "Mısır", "GHA": "Gana", "KEN": "Kenya", "MWI": "Malavi", "MAR": "Fas",
    "NGA": "Nijerya", "RWA": "Ruanda", "SEN": "Senegal", "RSA": "Güney Afrika", "TAN": "Tanzanya",
    "UGA": "Uganda", "ZAM": "Zambiya", "ZIM": "Zimbabve", "CHN": "Çin", "JPN": "Japonya", "KAZ": "Kazakistan",
    "CRC": "Kosta Rika", "KSA": "Suudi Arabistan", "MEX": "Meksika", "USA": "ABD/Kanada", "CAN": "ABD/Kanada",
    "AUS": "Avustralya",
}
CC_COUNTRY = {**FIFA_CC, **CC_COUNTRY}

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
    """'2025-26' -> '2025–26 Süper Lig'; takvim yılı ligi: '2026-27' -> '2026 Campeonato Brasileiro Série A'"""
    if LEAGUES[league].get("calendar"):
        return f"{season[:4]} {LEAGUES[league]['wiki']}"
    return f"{season[:4]}–{season[5:7]} {LEAGUES[league]['wiki']}"


def current_season(league: str, today) -> str:
    """Ligin güncel sezon anahtarı (takvim yılı liglerinde bugünün yılı)."""
    if LEAGUES[league].get("calendar"):
        return f"{today.year}-{str(today.year + 1)[2:]}"
    return CURRENT_SEASON


def season_dash(season: str) -> str:
    return f"{season[:4]}–{season[5:7]}"

