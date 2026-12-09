"""Onaylanan uç noktaların kataloğu. Yeni kaynak için izin ve şema birlikte incelenir."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Feed:
    key: str
    provider: str
    url: str
    parser: str
    league: str
    season: str
    license: str
    min_rows: int
    ttl: int
    zone: str | None = None
    research: bool = False
    scope: str = ""


HOUR = 3600
DAY = HOUR * 24
RAW = "https://raw.githubusercontent.com/"
OF_JSON = RAW + "openfootball/football.json/master/"
OF_EUROPE = RAW + "openfootball/europe/master/turkey/"
OF_UCL = RAW + "openfootball/champions-league/master/"
OPENLIGA = "https://api.openligadb.de/getmatchdata/"
SB = RAW + "hudl/open-data/master/data/"
CC0 = "CC0-1.0"
ODBL = "ODbL-1.0"
STATSBOMB = "StatsBomb Open Data — araştırma ve atıf koşulları"

# Şu anda yanıtı ve biçimi denenen sezon dosyaları. Sezon değişimini denetleyip kataloğa ekleyin.
JSON_LEAGUES = {
    "en.1": ("eng1", "Europe/London", 380),
    "en.2": ("eng2", "Europe/London", 552),
    "de.1": ("de1", "Europe/Berlin", 306),
    "es.1": ("es1", "Europe/Madrid", 380),
    "fr.1": ("fr1", "Europe/Paris", 306),
    "it.1": ("it1", "Europe/Rome", 380),
    "nl.1": ("nl1", "Europe/Amsterdam", 306),
    "pt.1": ("pt1", "Europe/Lisbon", 306),
}
FEEDS = [
    Feed("of-" + league, "openfootball", OF_JSON + "2026-27/" + code + ".json",
         "football_json", league, "2026-27", CC0, count, 12 * HOUR, zone)
    for code, (league, zone, count) in JSON_LEAGUES.items()
]
FEEDS += [
    Feed("of-br1", "openfootball", OF_JSON + "2026/br.1.json", "football_json",
         "br1", "2026", CC0, 380, 12 * HOUR),
    *[
        Feed("of-tr1-" + season, "openfootball", OF_EUROPE + season + "_tr1.txt",
             "football_txt", "tr1", season, CC0, 250,
             12 * HOUR if season == "2026-27" else 180 * DAY, "Europe/Istanbul")
        for season in ("2018-19", "2019-20", "2020-21", "2023-24", "2024-25", "2025-26", "2026-27")
    ],
    Feed("of-tr2", "openfootball", OF_EUROPE + "2019-20_tr2.txt", "football_txt",
         "tr2", "2019-20", CC0, 300, 180 * DAY, "Europe/Istanbul"),
    Feed("of-trcup", "openfootball", OF_EUROPE + "2024-25_trcup.txt", "football_txt",
         "trcup", "2024-25", CC0, 155, 180 * DAY, "Europe/Istanbul"),
    Feed("of-ucl", "openfootball", OF_UCL + "2025-26/cl.txt", "football_txt",
         "ucl", "2025-26", CC0, 140, 180 * DAY),
    Feed("ol-de1", "openligadb", OPENLIGA + "bl1/2026", "openliga",
         "de1", "2026-27", ODBL, 306, 12 * HOUR, "Europe/Berlin", scope="bl1"),
    Feed("ol-de2", "openligadb", OPENLIGA + "bl2/2026", "openliga",
         "de2", "2026-27", ODBL, 306, 12 * HOUR, "Europe/Berlin", scope="bl2"),
    Feed("ol-dfb", "openligadb", OPENLIGA + "dfb/2025", "openliga",
         "dfb", "2025-26", ODBL, 60, 180 * DAY, "Europe/Berlin", scope="dfb"),
    Feed("intl-men", "international-results", RAW + "martj42/international_results/master/results.csv",
         "international", "intl-men", "all", CC0, 45000, 7 * DAY),
    Feed("intl-women", "international-results", RAW + "martj42/womens-international-results/master/results.csv",
         "international", "intl-women", "all", CC0, 10000, 7 * DAY),
    Feed("intl-men-goals", "international-results", RAW + "martj42/international_results/master/goalscorers.csv",
         "international_goals", "intl-men", "all", CC0, 40000, 7 * DAY),
    Feed("sb-euro24", "statsbomb", SB + "matches/55/282.json", "stats_matches",
         "euro", "2024", STATSBOMB, 50, 180 * DAY, research=True),
]
for match in ("3938639", "3930174", "3942382", "3930184", "3941022"):
    for kind in ("events", "lineups"):
        FEEDS.append(Feed("sb-" + match + "-" + kind, "statsbomb", SB + kind + "/" + match + ".json",
                          "stats_" + kind, "euro", "2024", STATSBOMB, 1000 if kind == "events" else 2,
                          180 * DAY, research=True, scope=match))

# Ulusal takım veri setlerinde geçmişteki şehir veya turnuva adları bir takım kimliği sayılmaz.
# Bu eşlemeler aynı maçın iki sağlayıcıda bağımsız doğrulanabilmesi için sınırlı tutulur.
GERMAN_ALIASES = {
    "bayern munchen": "bayern munich", "fc bayern munchen": "bayern munich",
    "bayern munich": "bayern munich", "bayern munchen fc": "bayern munich",
    "fc bayern munich": "bayern munich",
    "borussia monchengladbach": "monchengladbach", "bor monchengladbach": "monchengladbach",
    "borussia m gladbach": "monchengladbach",
    "1 fsv mainz 05": "mainz 05", "fsv mainz 05": "mainz 05",
    "1 fc union berlin": "union berlin", "fc union berlin": "union berlin",
    "1 fc koln": "koln", "fc koln": "koln", "1 fc cologne": "koln",
    "tsg 1899 hoffenheim": "hoffenheim", "tsg hoffenheim": "hoffenheim",
    "sv 07 elversberg": "elversberg", "sv elversberg": "elversberg",
    "sv werder bremen": "werder bremen",
    "sc paderborn 07": "paderborn", "sc paderborn": "paderborn",
    "fc augsburg": "augsburg", "sc freiburg": "freiburg",
    "1 fc heidenheim 1846": "heidenheim", "1 fc heidenheim": "heidenheim",
    "fc st pauli": "st pauli", "1 fc st pauli": "st pauli",
    "hamburger sv": "hamburg", "hamburger sport verein": "hamburg",
    "sv darmstadt 98": "darmstadt", "darmstadt 98": "darmstadt",
    "vfl wolfsburg": "wolfsburg", "bayer 04 leverkusen": "leverkusen",
    "bayer leverkusen": "leverkusen", "vfb stuttgart": "stuttgart",
    "vfl bochum": "bochum", "bundesliga": "bundesliga",
}
