"""Lig ve kaynak yapılandırması.

Bir ligin sitede yayımlanması için `enabled=True` olmalı VE build sırasında
veri kalite kontrollerini + kronolojik sınav eşiğini geçmelidir (bkz. build.py).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
STATE_DIR = ROOT / "data" / "state"
SITE_DIR = ROOT / "site"
SITE_DATA_DIR = SITE_DIR / "data"
REPORTS_DIR = ROOT / "docs" / "raporlar"

USER_AGENT = "FOAM-football-probability-engine/1.0 (non-commercial research; low-frequency batch)"

OPENFOOTBALL_TREE_URL = "https://api.github.com/repos/openfootball/europe/git/trees/master?recursive=1"
OPENFOOTBALL_RAW = "https://raw.githubusercontent.com/openfootball/europe/master/"
OPENFOOTBALL_COMMITS = "https://api.github.com/repos/openfootball/europe/commits?per_page=1&path="
WIKI_API = "https://en.wikipedia.org/w/api.php"

CURRENT_SEASON = "2026-27"

LEAGUES = {
    "tr1": {
        "name": "Türkiye Süper Lig",
        "short": "Süper Lig",
        "of_folder": "turkey",
        "of_code": "tr1",
        "wiki_title": "Süper Lig",
        "enabled": True,
    },
    "nl1": {
        "name": "Hollanda Eredivisie",
        "short": "Eredivisie",
        "of_folder": "netherlands",
        "of_code": "nl1",
        "wiki_title": "Eredivisie",
        "enabled": True,
    },
    "pt1": {
        "name": "Portekiz Primeira Liga",
        "short": "Primeira Liga",
        "of_folder": "portugal",
        "of_code": "pt1",
        "wiki_title": "Primeira Liga",
        "enabled": True,
    },
}


def wiki_page(league: str, season: str) -> str:
    """'2025-26' -> '2025–26 Süper Lig'"""
    return f"{season[:4]}–{season[5:7]} {LEAGUES[league]['wiki_title']}"
