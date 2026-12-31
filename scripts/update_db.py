#!/usr/bin/env python3
"""
Builds and updates data/devices.json, data/firmware.json, and data/jailbreaks.json
from trusted public sources without inventing firmware compatibilities:
  - https://ftvdb.com/echo/firmware/
  - https://github.com/Gamer92000/echo-dot-assist
  - https://github.com/HuskerMinion/techo5-dot
  - https://github.com/HuskerMinion/techo5
  - https://pypi.org/project/firebreak/ (and bboe/firebreak, Gamer92000/gamer-firebreak)
"""

from __future__ import annotations

import argparse
import datetime as dt
import html as htmllib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

USER_AGENT = "IsMyAlexaPatched-DB-Updater/1.0"

SOURCES = [
    "https://ftvdb.com/echo/firmware/",
    "https://github.com/Gamer92000/echo-dot-assist",
    "https://github.com/HuskerMinion/techo5-dot",
    "https://github.com/HuskerMinion/techo5",
    "https://pypi.org/project/firebreak/",
]

# Verified jailbreak projects and their GitHub / upstream links
JAILBREAKS: dict[str, dict[str, Any]] = {
    "firebreak_biscuit": {
        "id": "firebreak_biscuit",
        "name": "firebreak (amonet-biscuit)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks and roots Echo Dot 2nd Gen via amonet-biscuit (Fire OS 5 or 6).",
    },
    "firebreak_radar": {
        "id": "firebreak_radar",
        "name": "firebreak (amonet-radar)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks and roots Echo 2nd Gen via amonet-radar (Fire OS 6).",
    },
    "firebreak_donut": {
        "id": "firebreak_donut",
        "name": "firebreak (kamakiri-donut)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks and roots Echo Dot 3rd Gen (2018) via kamakiri-donut BootROM exploit.",
    },
    "firebreak_cupcake": {
        "id": "firebreak_cupcake",
        "name": "firebreak (kamakiri-cupcake)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks and roots Echo Input via kamakiri-cupcake BootROM exploit.",
    },
    "firebreak_rook": {
        "id": "firebreak_rook",
        "name": "firebreak (amonet-rook)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "techo5", "github": "https://github.com/HuskerMinion/techo5"},
        ],
        "summary": "Unlocks and roots Echo Spot 1st Gen via amonet-rook (Fire OS 5).",
    },
    "firebreak_cronos": {
        "id": "firebreak_cronos",
        "name": "firebreak (amonet-cronos)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5", "github": "https://github.com/HuskerMinion/techo5"},
        ],
        "summary": "Unlocks and roots Echo Show 5 2nd Gen via amonet-cronos v2.0.2 (build 8848 patched).",
    },
    "firebreak_sapphire": {
        "id": "firebreak_sapphire",
        "name": "firebreak (kamakiri-sapphire)",
        "project": "firebreak",
        "github": "https://github.com/bboe/firebreak",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [],
        "summary": "Unlocks and roots Echo Link via kamakiri-sapphire BootROM exploit.",
    },
    "gamer_firebreak_cannoli": {
        "id": "gamer_firebreak_cannoli",
        "name": "gamer-firebreak (cannoli)",
        "project": "gamer-firebreak",
        "github": "https://github.com/Gamer92000/gamer-firebreak",
        "pypi": None,
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks Echo Dot 5th Gen via soldered USB bootloader access (requires 8349/8888 or upgrade).",
    },
    "gamer_firebreak_cheesecake": {
        "id": "gamer_firebreak_cheesecake",
        "name": "gamer-firebreak (cheesecake)",
        "project": "gamer-firebreak",
        "github": "https://github.com/Gamer92000/gamer-firebreak",
        "pypi": None,
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Experimental unlock for Echo Dot 5th Gen with Clock via soldered USB bootloader access.",
    },
    "gamer_firebreak_brownie": {
        "id": "gamer_firebreak_brownie",
        "name": "gamer-firebreak (brownie)",
        "project": "gamer-firebreak",
        "github": "https://github.com/Gamer92000/gamer-firebreak",
        "pypi": None,
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks Echo Dot 4th Gen via soldered USB bootloader access.",
    },
    "gamer_firebreak_laser": {
        "id": "gamer_firebreak_laser",
        "name": "gamer-firebreak (laser)",
        "project": "gamer-firebreak",
        "github": "https://github.com/Gamer92000/gamer-firebreak",
        "pypi": None,
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Unlocks Echo 4th Gen via soldered USB preloader access.",
    },
    "techo5_checkers": {
        "id": "techo5_checkers",
        "name": "echo-dot-assist / TECHO5 (amonet-checkers)",
        "project": "echo-dot-assist",
        "github": "https://github.com/Gamer92000/echo-dot-assist",
        "pypi": None,
        "related": [
            {"name": "techo5", "github": "https://github.com/HuskerMinion/techo5"},
        ],
        "summary": "Uses amonet-checkers v2.0.1 unlock (build 8848 ships patched 2026-04-15 bootloader).",
    },
    "techo5_crown": {
        "id": "techo5_crown",
        "name": "firebreak / echo-dot-assist (amonet-crown)",
        "project": "echo-dot-assist",
        "github": "https://github.com/Gamer92000/echo-dot-assist",
        "pypi": "https://pypi.org/project/firebreak/",
        "related": [
            {"name": "firebreak", "github": "https://github.com/bboe/firebreak"},
            {"name": "techo5", "github": "https://github.com/HuskerMinion/techo5"},
        ],
        "summary": "Uses amonet-crown v2.0.1 unlock (builds 8848 and newer ship patched 2026-04-15 bootloader).",
    },
    "techo5_athena": {
        "id": "techo5_athena",
        "name": "TECHO5 / echo-dot-assist (saiyaku-athena)",
        "project": "techo5",
        "github": "https://github.com/HuskerMinion/techo5",
        "pypi": None,
        "related": [
            {"name": "echo-dot-assist", "github": "https://github.com/Gamer92000/echo-dot-assist"},
        ],
        "summary": "Uses saiyaku-athena exploit; confirmed on specific Fire OS 7 builds (5131, 7080, 7082, 7806, 7809).",
    },
    "echo_mt8167_crumpet": {
        "id": "echo_mt8167_crumpet",
        "name": "echo-mt8167-installer / TECHO5 Dot (crumpet)",
        "project": "echo-mt8167-installer",
        "github": "https://github.com/Devily0204/echo-mt8167-installer",
        "pypi": None,
        "related": [
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "RAM recovery and bootchain unlock for Echo Dot 3rd Gen Refresh (NS6548/3252 to NS65751/8888).",
    },
    "echo_mt8167_doebrite": {
        "id": "echo_mt8167_doebrite",
        "name": "echo-mt8167-installer (doebrite)",
        "project": "echo-mt8167-installer",
        "github": "https://github.com/Devily0204/echo-mt8167-installer",
        "pypi": None,
        "related": [],
        "summary": "RAM recovery and bootchain unlock for Echo Dot 3rd Gen with Clock (NS6561/4955N, NS6573/6562-NS65751/8888).",
    },
    "echo_plus_2_unlock": {
        "id": "echo_plus_2_unlock",
        "name": "echo-plus-2-unlock / TECHO5 Dot (lidar)",
        "project": "echo-plus-2-unlock",
        "github": "https://github.com/davidwatters/echo-plus-2-unlock",
        "pypi": None,
        "related": [
            {"name": "techo5-dot", "github": "https://github.com/HuskerMinion/techo5-dot"},
        ],
        "summary": "Experimental BootROM unlock for Echo Plus 2nd Gen via soldered test points.",
    },
    "techo5_ganache": {
        "id": "techo5_ganache",
        "name": "TECHO5 Dot (ganache)",
        "project": "techo5-dot",
        "github": "https://github.com/HuskerMinion/techo5-dot",
        "pypi": None,
        "related": [],
        "summary": "Installs TECHO5 on Echo Dot 4th Gen with Clock via soldered USB pads (some LED chips unconfirmed).",
    },
    "techo5_churro": {
        "id": "techo5_churro",
        "name": "TECHO5 Dot (churro)",
        "project": "techo5-dot",
        "github": "https://github.com/HuskerMinion/techo5-dot",
        "pypi": None,
        "related": [],
        "summary": "Experimental Linux 6.18 install on Echo Pop (updated builds need --flash-boot; Macronix flash unsupported).",
    },
    "echo1_debug_pads": {
        "id": "echo1_debug_pads",
        "name": "Echo Gen 1 Hardware Debug Pads",
        "project": "reversec-advisory",
        "github": None,
        "url": "https://reversec.com/labs/advisories/2017/08/amazon-echo-rooting",
        "pypi": None,
        "related": [],
        "summary": "Hardware SD-boot exploit via base debug pads on 2015/2016 PCBs; patched in hardware on 2017 revisions.",
    },
}

# Comprehensive Echo device catalog grounded in FTVDB, echo-dot-assist, techo5, techo5-dot, and firebreak
DEVICES: dict[str, dict[str, Any]] = {
    "dot2": {
        "id": "dot2",
        "name": "Echo Dot Gen 2 (2016)",
        "codename": "biscuit",
        "package": "com.amazon.biscuit.android.os",
        "primaryModel": "RS03QR",
        "models": ["RS03QR", "AEOBC"],
        "osFamily": "Fire OS 5 / 6",
        "jailbreakId": "firebreak_biscuit",
        "defaultStatus": "unknown",
        "notes": "Micro-USB unlock via firebreak / amonet-biscuit.",
    },
    "dot3_2018": {
        "id": "dot3_2018",
        "name": "Echo Dot Gen 3 (2018)",
        "codename": "donut",
        "package": "com.amazon.donut.android.os",
        "primaryModel": "D9N29T",
        "models": ["D9N29T", "AEODN"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "firebreak_donut",
        "defaultStatus": "unknown",
        "notes": "BootROM unlock via kamakiri-donut (action button at power-on; USB test pads or pogo pins).",
    },
    "dot3_2019": {
        "id": "dot3_2019",
        "name": "Echo Dot Gen 3 Refresh (2019)",
        "codename": "crumpet",
        "package": "com.amazon.crumpet.android.os",
        "primaryModel": "C78MP8",
        "models": ["C78MP8", "AEOCP"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "echo_mt8167_crumpet",
        "defaultStatus": "unknown",
        "notes": "Raw-NAND board; unlocked via echo-mt8167-installer on qualified builds NS6548/3252 to NS65751/8888.",
    },
    "dot3_clock": {
        "id": "dot3_clock",
        "name": "Echo Dot Gen 3 with Clock (2019)",
        "codename": "doebrite",
        "package": "com.amazon.doebrite.android.os",
        "primaryModel": "36EBT3",
        "models": ["36EBT3", "AEODB"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "echo_mt8167_doebrite",
        "defaultStatus": "unknown",
        "notes": "Unlocked via echo-mt8167-installer on qualified builds (NS6561/4955N, NS6573/6562 to NS65751/8888). Not supported by TECHO5.",
    },
    "dot4": {
        "id": "dot4",
        "name": "Echo Dot Gen 4 (2020)",
        "codename": "brownie",
        "package": "com.amazon.brownie.android.os",
        "primaryModel": "B7W64E",
        "models": ["B7W64E", "AEOBN"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "gamer_firebreak_brownie",
        "defaultStatus": "unknown",
        "notes": "Also covers Echo Dot Kids Edition Gen 4 (B7W64E). Requires USB test pads (tape over 12V pad TM91).",
    },
    "dot4_clock": {
        "id": "dot4_clock",
        "name": "Echo Dot Gen 4 with Clock (2020)",
        "codename": "ganache",
        "package": "com.amazon.ganache.android.os",
        "primaryModel": "B7W644",
        "models": ["B7W644", "AEOGN"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "techo5_ganache",
        "defaultStatus": "unknown",
        "notes": "Requires USB test pads (tape over 12V pad TM91). LED clock confirmed on TI LP5036 boards.",
    },
    "dot5": {
        "id": "dot5",
        "name": "Echo Dot Gen 5 (2022)",
        "codename": "cannoli",
        "package": "com.amazon.cannoli.android.os",
        "primaryModel": "C2N6L4",
        "models": ["C2N6L4", "AEOCA"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "gamer_firebreak_cannoli",
        "defaultStatus": "unknown",
        "notes": "Requires USB test pads. Builds older than 8149 need a one-way eFuse upgrade to 8349.",
    },
    "dot5_clock": {
        "id": "dot5_clock",
        "name": "Echo Dot Gen 5 with Clock (2022)",
        "codename": "cheesecake",
        "package": "com.amazon.cheesecake.android.os",
        "primaryModel": "C4E8S3",
        "models": ["C4E8S3", "AEOCZ"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "gamer_firebreak_cheesecake",
        "defaultStatus": "experimental",
        "notes": "Experimental support; tested on very few units via gamer-firebreak and TECHO5 Dot.",
    },
    "dot_max": {
        "id": "dot_max",
        "name": "Echo Dot Max Gen 1 (2025)",
        "codename": "macaroon",
        "package": "com.amazon.macaroon.kepler.os",
        "primaryModel": "MA49CA",
        "models": ["MA49CA", "AEOMC"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "echo1": {
        "id": "echo1",
        "name": "Echo Gen 1 (2015/2016)",
        "codename": "echo1",
        "package": None,
        "primaryModel": "SK705DI",
        "models": ["SK705DI"],
        "osFamily": "Custom Linux (TI)",
        "jailbreakId": "echo1_debug_pads",
        "defaultStatus": "experimental",
        "notes": "2015/2016 hardware revisions are exploitable via base debug pads; 2017 PCB revisions patched the debug pads in hardware.",
    },
    "echo2": {
        "id": "echo2",
        "name": "Echo Gen 2 (2017)",
        "codename": "radar",
        "package": "com.amazon.radar.android.os",
        "primaryModel": "XC56PY",
        "models": ["XC56PY", "AEORD"],
        "osFamily": "Fire OS 5 / 6",
        "jailbreakId": "firebreak_radar",
        "defaultStatus": "unknown",
        "notes": "Unlocked via firebreak / amonet-radar (TECHO5 requires soldered internal USB).",
    },
    "echo3": {
        "id": "echo3",
        "name": "Echo Gen 3 (2019)",
        "codename": "pascal",
        "package": "com.amazon.pascal.android.os",
        "primaryModel": "R9P2A5",
        "models": ["R9P2A5", "AEOPC"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "echo4": {
        "id": "echo4",
        "name": "Echo Gen 4 (2020)",
        "codename": "laser",
        "package": "com.amazon.laser.android.os",
        "primaryModel": "L4S3RE",
        "models": ["L4S3RE", "AEOLS"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "gamer_firebreak_laser",
        "defaultStatus": "unknown",
        "notes": "Unlocked via gamer-firebreak preloader USB loader (tested on 8349 and 8888).",
    },
    "show1": {
        "id": "show1",
        "name": "Echo Show Gen 1 (2017)",
        "codename": "knight",
        "package": "com.amazon.knight.android.os",
        "primaryModel": "MW46WB",
        "models": ["MW46WB", "AEOKN"],
        "osFamily": "Fire OS 5",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "show2": {
        "id": "show2",
        "name": "Echo Show Gen 2 (2018)",
        "codename": "bishop",
        "package": "com.amazon.bishop.android.os",
        "primaryModel": "DW84JL",
        "models": ["DW84JL", "AEOBP"],
        "osFamily": "Fire OS 5",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Intel-based Echo Show. No known public exploit yet.",
    },
    "show5_gen1": {
        "id": "show5_gen1",
        "name": "Echo Show 5 Gen 1 (2019)",
        "codename": "checkers",
        "package": "com.amazon.checkers.android.os",
        "primaryModel": "H23K37",
        "models": ["H23K37", "AEOCH"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "techo5_checkers",
        "defaultStatus": "unknown",
        "notes": "Micro-USB unlock via amonet-checkers v2.0.1. Build 8848 ships a patched 2026-04-15 bootloader.",
    },
    "show5_gen2": {
        "id": "show5_gen2",
        "name": "Echo Show 5 Gen 2 (2021)",
        "codename": "cronos",
        "package": "com.amazon.cronos.android.os",
        "primaryModel": "C76N8S",
        "models": ["C76N8S", "AEOCN"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "firebreak_cronos",
        "defaultStatus": "unknown",
        "notes": "Micro-USB unlock via firebreak / amonet-cronos v2.0.2. Build 8848 is explicitly patched/refused.",
    },
    "show5_gen3": {
        "id": "show5_gen3",
        "name": "Echo Show 5 Gen 3 (2023)",
        "codename": "hypnos",
        "package": "com.amazon.hypnos.kepler.os",
        "primaryModel": "H97N6S",
        "models": ["H97N6S", "AEOHP"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "show8_gen1": {
        "id": "show8_gen1",
        "name": "Echo Show 8 Gen 1 (2019)",
        "codename": "crown",
        "package": "com.amazon.crown.android.os",
        "primaryModel": "C7H6N3",
        "models": ["C7H6N3", "AEOCW"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "techo5_crown",
        "defaultStatus": "unknown",
        "notes": "Micro-USB unlock via amonet-crown v2.0.1 up to build 8151; builds 8848+ ship patched 2026-04-15 bootloader.",
    },
    "show8_gen2": {
        "id": "show8_gen2",
        "name": "Echo Show 8 Gen 2 (2021)",
        "codename": "athena",
        "package": "com.amazon.athena.android.os",
        "primaryModel": "A8H3N2",
        "models": ["A8H3N2", "AEOAT"],
        "osFamily": "Fire OS 7",
        "jailbreakId": "techo5_athena",
        "defaultStatus": "unknown",
        "notes": "Unlocked via saiyaku-athena. Only specific Fire OS 7 builds are confirmed working.",
    },
    "show8_gen3": {
        "id": "show8_gen3",
        "name": "Echo Show 8 Gen 3 (2023)",
        "codename": "rhodes",
        "package": "com.amazon.rhodes.android.os",
        "primaryModel": "R85SD6",
        "models": ["R85SD6", "AEORH"],
        "osFamily": "Fire OS 7",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "show8_gen4": {
        "id": "show8_gen4",
        "name": "Echo Show 8 Gen 4 (2025)",
        "codename": "madeleine",
        "package": "com.amazon.madeleine.kepler.os",
        "primaryModel": "MD6NE4",
        "models": ["MD6NE4", "AEOMD"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "show10_gen3": {
        "id": "show10_gen3",
        "name": "Echo Show 10 Gen 3 (2021)",
        "codename": "theia",
        "package": "com.amazon.theia.android.os",
        "primaryModel": "T4E4AT",
        "models": ["T4E4AT", "AEOTA"],
        "osFamily": "Fire OS 7",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "show11": {
        "id": "show11",
        "name": "Echo Show 11 Gen 1 (2025)",
        "codename": "electra",
        "package": "com.amazon.electra.kepler.os",
        "primaryModel": "E78T24",
        "models": ["E78T24", "AEOEL"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "show15_gen1": {
        "id": "show15_gen1",
        "name": "Echo Show 15 Gen 1 (2021)",
        "codename": "hoya",
        "package": "com.amazon.hoya.android.os",
        "primaryModel": "H6Y2A5",
        "models": ["H6Y2A5", "AEOHY"],
        "osFamily": "Fire OS 7",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "show15_gen2": {
        "id": "show15_gen2",
        "name": "Echo Show 15 Gen 2 (2024)",
        "codename": "cypress",
        "package": "com.amazon.cypress.android.os",
        "primaryModel": "CP38RE",
        "models": ["CP38RE", "AEOCY"],
        "osFamily": "Fire OS 7",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "show21": {
        "id": "show21",
        "name": "Echo Show 21 (2024)",
        "codename": "sycamore",
        "package": "com.amazon.sycamore.android.os",
        "primaryModel": "SY7323",
        "models": ["SY7323", "AEOSY"],
        "osFamily": "Fire OS 7",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "plus1": {
        "id": "plus1",
        "name": "Echo Plus Gen 1 (2017)",
        "codename": "sonar",
        "package": "com.amazon.sonar.android.os",
        "primaryModel": "ZE39KL",
        "models": ["ZE39KL", "AEOSN"],
        "osFamily": "Fire OS 5",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "plus2": {
        "id": "plus2",
        "name": "Echo Plus Gen 2 (2018)",
        "codename": "lidar",
        "package": "com.amazon.lidar.android.os",
        "primaryModel": "L9D29R",
        "models": ["L9D29R", "AEOLR"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "echo_plus_2_unlock",
        "defaultStatus": "experimental",
        "notes": "Experimental BootROM unlock via soldered test points (stay away from 17V pad TM33).",
    },
    "spot": {
        "id": "spot",
        "name": "Echo Spot Gen 1 (2017)",
        "codename": "rook",
        "package": "com.amazon.rook.android.os",
        "primaryModel": "VN94DQ",
        "models": ["VN94DQ", "AEORK"],
        "osFamily": "Fire OS 5",
        "jailbreakId": "firebreak_rook",
        "defaultStatus": "unknown",
        "notes": "Unlocked via firebreak / amonet-rook (Fire OS 5).",
    },
    "spot_gen2": {
        "id": "spot_gen2",
        "name": "Echo Spot Gen 2 (2024)",
        "codename": "baklava",
        "package": "com.amazon.baklava.kepler.os",
        "primaryModel": "BV84J9",
        "models": ["BV84J9", "AEOBL"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "input": {
        "id": "input",
        "name": "Echo Input (2018)",
        "codename": "cupcake",
        "package": "com.amazon.cupcake.android.os",
        "primaryModel": "C1125P",
        "models": ["C1125P", "AEOCK"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "firebreak_cupcake",
        "defaultStatus": "unknown",
        "notes": "Micro-USB BootROM unlock via firebreak / kamakiri-cupcake.",
    },
    "input_portable": {
        "id": "input_portable",
        "name": "Echo Input Portable (2019)",
        "codename": "cupcake_portable",
        "package": None,
        "primaryModel": "RA73E6",
        "models": ["RA73E6"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Shares Echo Input codename (cupcake) in catalog, but has never been tested or confirmed.",
    },
    "link": {
        "id": "link",
        "name": "Echo Link (2018)",
        "codename": "sapphire",
        "package": "com.amazon.sapphire.android.os",
        "primaryModel": "SXP16E",
        "models": ["SXP16E", "AEOSP"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "firebreak_sapphire",
        "defaultStatus": "unknown",
        "notes": "Internal micro-USB BootROM unlock via firebreak / kamakiri-sapphire.",
    },
    "link_amp": {
        "id": "link_amp",
        "name": "Echo Link Amp (2019)",
        "codename": "kyanite",
        "package": "com.amazon.kyanite.android.os",
        "primaryModel": "AEOKY",
        "models": ["AEOKY", "K9Y29E"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Uses its own LK and TEE (different from Echo Link); kamakiri-sapphire is not for Link Amp.",
    },
    "pop": {
        "id": "pop",
        "name": "Echo Pop Gen 1 (2023)",
        "codename": "churro",
        "package": "com.amazon.churro.android.os",
        "primaryModel": "C2H4R9",
        "models": ["C2H4R9", "AEOCO"],
        "osFamily": "Fire OS 6",
        "jailbreakId": "techo5_churro",
        "defaultStatus": "experimental",
        "notes": "Experimental USB-pad install via TECHO5 Dot; updated builds require --flash-boot and Macronix flash chips are unsupported.",
    },
    "flex": {
        "id": "flex",
        "name": "Echo Flex (2019)",
        "codename": "croissant",
        "package": "com.amazon.croissant.android.os",
        "primaryModel": "C77A68",
        "models": ["C77A68", "AEOCR"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "studio": {
        "id": "studio",
        "name": "Echo Studio Gen 1 (2019/2022)",
        "codename": "octave",
        "package": "com.amazon.octave.android.os",
        "primaryModel": "O2T2V3",
        "models": ["O2T2V3", "AEOOT"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "studio_gen2": {
        "id": "studio_gen2",
        "name": "Echo Studio Gen 2 (2025)",
        "codename": "persimmon",
        "package": "com.amazon.persimmon.kepler.os",
        "primaryModel": "P8Z7MN",
        "models": ["P8Z7MN", "AEOPS"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "sub": {
        "id": "sub",
        "name": "Echo Sub (2018)",
        "codename": "pablo",
        "package": "com.amazon.pablo.android.os",
        "primaryModel": "AEOPB",
        "models": ["AEOPB"],
        "osFamily": "Fire OS 6",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "No known public exploit yet.",
    },
    "hub": {
        "id": "hub",
        "name": "Echo Hub Gen 1 (2024)",
        "codename": "galileo",
        "package": "com.amazon.galileo.kepler.os",
        "primaryModel": "G6A87E",
        "models": ["G6A87E", "AEOGL"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
    "time": {
        "id": "time",
        "name": "Echo Time (2026)",
        "codename": "brioche",
        "package": "com.amazon.brioche.kepler.os",
        "primaryModel": "AEOBO",
        "models": ["AEOBO"],
        "osFamily": "Vega OS",
        "jailbreakId": None,
        "defaultStatus": "unknown",
        "notes": "Runs Vega OS. No known public exploit or jailbreak.",
    },
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_ftvdb_device_page(pkg: str, html_text: str) -> list[dict[str, str]]:
    cleaned = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html_text, flags=re.S)
    cleaned = htmllib.unescape(re.sub(r"<[^>]+>", "\n", cleaned))
    lines = [re.sub(r"\s+", " ", l).strip() for l in cleaned.splitlines() if l.strip()]

    records: list[dict[str, str]] = []
    i = 0
    while i < len(lines) - 5:
        if lines[i] == "Version" and lines[i + 2] == "Build code":
            ver = lines[i + 1]
            build_code = lines[i + 3]
            recorded = lines[i + 5] if lines[i + 4] == "Recorded" else ""
            if ver != "Build code" and build_code != "Recorded":
                records.append({
                    "fullVersion": ver,
                    "buildCode": build_code.lstrip("0") or "0",
                    "recorded": recorded,
                })
                i += 6
                continue
        i += 1
    return records


def extract_version_parts(full_version: str, build_code: str) -> tuple[str, str, str]:
    """Extract (version, buildLabel, buildNumber) from an FTVDB version string."""
    # Example 1: Fire OS 6575.1 (NS65751/8888)
    m = re.match(r"^(?:Fire OS|Vega OS)\s+([^\s(]+)\s*\(([^)]+)\)$", full_version.strip(), re.I)
    if m:
        version = m.group(1).strip()
        label = m.group(2).strip()
        m_num = re.search(r"/(\d+)$", label)
        if m_num:
            return version, label, m_num.group(1)
        if label.isdigit():
            return version, label, label
        return version, label, ""

    # Example 2: Vega OS 2.0 (Echo Ship 1575 hf/306)
    m2 = re.match(r"^Vega OS\s+([^\s(]+)\s*\(([^)]+)\)$", full_version.strip(), re.I)
    if m2:
        version = m2.group(1).strip()
        label = m2.group(2).strip()
        m_num = re.search(r"/(\d+)$", label)
        return version, label, (m_num.group(1) if m_num else "")

    return full_version.strip(), "", build_code


def fetch_firebreak_verified_builds() -> dict[str, dict[str, bool]]:
    """
    Fetch BUILDS dicts from bboe/firebreak and Gamer92000/gamer-firebreak.
    Returns {codename: {build_key: verified_bool}}.
    """
    repo_map = {
        "bboe/firebreak": ["biscuit", "radar", "donut", "cupcake", "rook", "cronos", "sapphire"],
        "Gamer92000/gamer-firebreak": ["cannoli", "cheesecake", "brownie", "laser"],
    }
    out: dict[str, dict[str, bool]] = {}
    for repo, names in repo_map.items():
        for name in names:
            url = f"https://raw.githubusercontent.com/{repo}/main/firebreak/devices/{name}.py"
            try:
                src = fetch_text(url)
            except Exception:
                continue
            m = re.search(r"BUILDS\s*=\s*\{(.*?)\n\}", src, re.S)
            if not m:
                continue
            entries: dict[str, bool] = {}
            for em in re.finditer(r'"([^"]+)":\s*cdn_ota\((.*?)\),', m.group(1), re.S):
                key = em.group(1)
                body = em.group(2)
                entries[key] = "verified=True" in body
            out[name] = entries
    return out


def classify_build(
    codename: str,
    version: str,
    build_number: str,
    build_code: str,
    fb_builds: dict[str, dict[str, bool]],
) -> tuple[str, bool, str]:
    """
    Strictly classify a build into ('jailbreakable' | 'patched' | 'experimental' | 'unknown', verified, note)
    based ONLY on documented evidence from the trusted sources.
    """
    # Devices with no public exploit
    no_exploit_codenames = {
        "knight", "sonar", "bishop", "pascal", "octave", "croissant", "pablo",
        "kyanite", "theia", "hoya", "rhodes", "cypress", "sycamore",
        "hypnos", "galileo", "baklava", "macaroon", "persimmon", "madeleine",
        "electra", "brioche", "cupcake_portable",
    }
    if codename in no_exploit_codenames:
        return "unknown", False, "No public jailbreak or exploit is known for this device."

    # --- firebreak officially supported devices ---
    if codename == "biscuit":
        fb_map = fb_builds.get("biscuit", {})
        # Match either build_number (Fire OS 6) or version / version-suffix (Fire OS 5)
        fos5_key = None
        if version.startswith("5."):
            if build_code == "564197320":
                fos5_key = "5.5.0.3-1973"
            else:
                fos5_key = version
        if build_number in fb_map or (fos5_key and fos5_key in fb_map):
            return "jailbreakable", True, "Verified in firebreak (amonet-biscuit)."
        return "unknown", False, "Build not verified in firebreak or echo-dot-assist."

    if codename == "radar":
        fb_map = fb_builds.get("radar", {})
        if build_number in fb_map or (version == "5.5.5.4" and "5.5.5.4" in fb_map):
            return "jailbreakable", True, "Verified in firebreak (amonet-radar)."
        return "unknown", False, "Build not listed in firebreak (older unarchived LKs may fail fastbrick)."

    if codename == "donut":
        fb_map = fb_builds.get("donut", {})
        if build_number in fb_map:
            return "jailbreakable", True, "Verified in firebreak (kamakiri-donut BootROM unlock)."
        return "unknown", False, "Build not listed in firebreak survey."

    if codename == "cupcake":
        fb_map = fb_builds.get("cupcake", {})
        if build_number in fb_map:
            is_ver = fb_map[build_number]
            if is_ver:
                return "jailbreakable", True, "Verified on hardware in firebreak (kamakiri-cupcake)."
            return (
                "jailbreakable",
                False,
                "Supported by kamakiri-cupcake BootROM unlock (shares verified 6f7225e LK); exact build not individually marked verified in firebreak.",
            )
        return "unknown", False, "Build not listed in firebreak survey."

    if codename == "sapphire":
        fb_map = fb_builds.get("sapphire", {})
        if build_number in fb_map:
            return "jailbreakable", True, "Verified in firebreak (kamakiri-sapphire)."
        return "unknown", False, "Build not listed in firebreak survey."

    if codename == "rook":
        fb_map = fb_builds.get("rook", {})
        # Map Fire OS 5 build code to firebreak key
        rook_by_code = {
            "641575420": "5.5.3.1",
            "647591020": "5.5.3.4",
            "666694220": "5.5.4.6",
            "679758120": "5.5.5.3",
            "680766520": "5.5.5.4",
            "680767520": "5.5.5.4-7675",
            "681777120": "5.5.5.5",
            "690916520": "5.5.6.9",
            "690917620": "5.5.6.9-9176",
            "690918020": "5.5.6.9-9180",
            "690918120": "5.5.6.9-9181",
        }
        if build_code in rook_by_code and rook_by_code[build_code] in fb_map:
            return "jailbreakable", True, "Verified in firebreak (amonet-rook)."
        return "unknown", False, "Build not listed in firebreak survey."

    if codename == "cronos":
        # Explicitly documented in firebreak unlocking.md & cronos.py:
        # 8848 ships fbacd25-20260415_111709 which amonet-cronos refuses!
        if build_number == "8848":
            return (
                "patched",
                True,
                "Patched: build 8848 ships bootloader fbacd25-20260415 which amonet-cronos fastbrick explicitly refuses.",
            )
        fb_map = fb_builds.get("cronos", {})
        if build_number in fb_map:
            return (
                "jailbreakable",
                True,
                "Verified in firebreak (amonet-cronos v2.0.2; note echo-dot-assist pins build 8149).",
            )
        return "unknown", False, "Build not verified in firebreak."

    if codename == "checkers":
        # firebreak-devices.md: 8848 ships fbacd25-20260415_104418 (same patched 2026-04-15 bootloader as cronos 8848)
        if build_number == "8848":
            return (
                "patched",
                True,
                "Patched: build 8848 ships bootloader fbacd25-20260415 (same patched 2026-04-15 LK/preloader as cronos 8848).",
            )
        if build_number == "2264":
            return (
                "experimental",
                False,
                "Ships 2019 LK cd178e6; compatibility with amonet-checkers v2.0.1 is unconfirmed.",
            )
        known_checkers_44072a3 = {
            "6086", "6190", "6200", "6206", "6208", "6225", "6436", "6451",
            "6558", "6567", "7575", "7577", "7595", "7630", "7632", "7636",
            "8146", "8149", "8150", "8151", "8851", "8890", "8892",
        }
        if build_number in known_checkers_44072a3:
            is_hw = build_number in {"7595", "8149"}
            return (
                "jailbreakable",
                is_hw,
                "Uses 44072a3 LK compatible with amonet-checkers v2.0.1 (echo-dot-assist pins build 8149).",
            )
        return "unknown", False, "Build not confirmed in documented sources."

    if codename == "crown":
        # firebreak-devices.md: 8848..8892 ship fbacd25-20260415_110052 (patched!)
        if build_number in {"8848", "8851", "8890", "8892"}:
            return (
                "patched",
                True,
                "Patched: builds 8848–8892 ship the 2026-04-15 bootloader (fbacd25) which blocks the amonet-crown USB fastbrick exploit.",
            )
        known_crown_44072a3 = {
            "6074", "6190", "6200", "6206", "6208", "6225", "6426", "6436",
            "6451", "6558", "6567", "7575", "7577", "7595", "7630", "7632",
            "7636", "8146", "8149", "8150", "8151",
        }
        if build_number in known_crown_44072a3:
            return (
                "jailbreakable",
                build_number == "6074",
                "Uses 44072a3 LK compatible with amonet-crown v2.0.1 (echo-dot-assist pins build 6074).",
            )
        return "unknown", False, "Build not confirmed in documented sources."

    if codename == "athena":
        # Verified in TECHO5 install-athena.md & echo-dot-assist/devices/athena
        if build_number in {"5131", "7080", "7082", "7806", "7809"}:
            return "jailbreakable", True, "Confirmed working with saiyaku-athena and TECHO5 / echo-dot-assist."
        if build_number in {"7077", "7860"}:
            return (
                "experimental",
                False,
                "Experimental/unconfirmed: mixed user reports for 7860; 7077 shares audio libs with 7080 but unlock is unconfirmed.",
            )
        return "unknown", False, "Not confirmed for saiyaku-athena; check XDA thread before flashing."

    if codename == "crumpet":
        # echo-mt8167-installer README: qualified Fire OS builds NS6548/3252 to NS65751/8888
        qualified_crumpet = {
            "3252", "4307", "4660", "4955", "6813", "6009", "6071", "6077",
            "6086", "6176", "6193", "6199", "6208", "6562", "8149", "8338",
            "8344", "8349", "8888",
        }
        if build_number in qualified_crumpet:
            return "jailbreakable", True, "Qualified build in echo-mt8167-installer (supported by TECHO5 Dot)."
        return "unknown", False, "Unqualified build hash is rejected fail-closed by echo-mt8167-installer."

    if codename == "doebrite":
        # echo-mt8167-installer README: qualified Fire OS builds NS6561/4955N and NS6573/6562 to NS65751/8888
        if build_number in {"4955", "6562", "8149", "8338", "8344", "8349", "8888"}:
            return (
                "experimental",
                False,
                "Qualified for echo-mt8167-installer unlock/root, but unsupported by TECHO5 Dot and echo-dot-assist.",
            )
        return "unknown", False, "Unqualified build hash is rejected fail-closed by echo-mt8167-installer."

    if codename == "brownie":
        # gamer-firebreak/docs/brownie.md: all 6 builds 6562..8888 share identical bootloader, U-Boot, TEE; 8149/8349/8888 tested
        if build_number in {"8149", "8349", "8888"}:
            return "jailbreakable", True, "Tested on hardware with gamer-firebreak / TECHO5 Dot / echo-dot-assist."
        if build_number in {"6562", "8338", "8344"}:
            return "jailbreakable", False, "Ships identical U-Boot/TEE/bootloader as 8349 per gamer-firebreak survey."
        return "unknown", False, "Build not verified in gamer-firebreak."

    if codename == "ganache":
        if build_number in {"6562", "8149", "8338", "8344", "8349", "8888"}:
            return (
                "experimental",
                build_number in {"8349", "8888"},
                "Supported by TECHO5 Dot (install-ganache.py); LED clock confirmed on TI LP5036 boards only.",
            )
        return "unknown", False, "Build not verified in TECHO5 Dot."

    if codename == "laser":
        if build_number in {"8349", "8888"}:
            return "jailbreakable", True, "Confirmed on hardware via gamer-firebreak and TECHO5 Dot."
        if build_number in {"6562", "8149", "8338", "8344"}:
            return (
                "experimental",
                False,
                "Shares 8349 U-Boot/TEE/bootloader on paper, but not pinned or tested in gamer-firebreak.",
            )
        return "unknown", False, "Build not verified in gamer-firebreak."

    if codename == "cannoli":
        if build_number in {"8349", "8888"}:
            return "jailbreakable", True, "Confirmed on hardware via gamer-firebreak and TECHO5 Dot."
        if build_number in {"8149", "8338", "8344"}:
            return (
                "experimental",
                False,
                "Shares 8349 firmware; gamer-firebreak can upgrade to 8349 or root in place (in-place root unbooted on hardware).",
            )
        if build_number in {"4936", "6562", "7577"}:
            return (
                "experimental",
                False,
                "Requires one-way eFuse upgrade to 8349 via gamer-firebreak (upgrade step untested on hardware).",
            )
        return "unknown", False, "Build newer than 8888 or unlisted; installer stops without writing."

    if codename == "cheesecake":
        if build_number in {"6562", "8149", "8338", "8344", "8349", "8888"}:
            return (
                "experimental",
                False,
                "Experimental: unlocked on very few units (8349/8888); display chip compatibility varies.",
            )
        return "unknown", False, "Build not verified in gamer-firebreak."

    if codename == "churro":
        if build_number in {"6562", "8149", "8338", "8344", "8349", "8888"}:
            return (
                "experimental",
                build_number in {"6562", "8888"},
                "Experimental TECHO5 Dot install (updated Pops require --flash-boot; Macronix flash chips unsupported).",
            )
        return "unknown", False, "Build not verified in TECHO5 Dot."

    if codename == "lidar":
        if build_number in {"8149", "8338", "8888"}:
            return (
                "experimental",
                False,
                "Experimental: echo-plus-2-unlock v0.2.1 tested on 3 units; requires soldered BROM wires and 2019 preloader.",
            )
        return "unknown", False, "Build not verified."

    return "unknown", False, "Compatibility unknown."


def main() -> None:
    parser = argparse.ArgumentParser(description="Update IsMyAlexaPatched JSON databases.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional local directory containing ftvdb_parsed.json (skips FTVDB HTTP if present).",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use existing data/firmware.json records instead of fetching from network.",
    )
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()

    ftvdb_data: dict[str, Any] = {}
    if args.cache_dir and (args.cache_dir / "ftvdb_parsed.json").exists():
        ftvdb_data = json.loads((args.cache_dir / "ftvdb_parsed.json").read_text(encoding="utf-8"))
    elif not args.offline:
        print("Fetching FTVDB Echo index...")
        index_html = fetch_text("https://ftvdb.com/echo/firmware/")
        pkg_paths = sorted(set(re.findall(r"/echo/firmware/(com\.amazon\.[a-z0-9_]+\.[a-z0-9_]+\.os)/", index_html)))
        for pkg in pkg_paths:
            print(f"  Fetching {pkg}...")
            page_html = fetch_text(f"https://ftvdb.com/echo/firmware/{pkg}/")
            recs = parse_ftvdb_device_page(pkg, page_html)
            ftvdb_data[pkg] = {"package": pkg, "records": recs}

    fb_builds: dict[str, dict[str, bool]] = {}
    if not args.offline:
        print("Fetching firebreak & gamer-firebreak device build definitions...")
        fb_builds = fetch_firebreak_verified_builds()

    # Load existing firmware.json if offline
    existing_fw: dict[str, Any] = {}
    fw_path = DATA_DIR / "firmware.json"
    if args.offline and fw_path.exists():
        existing_fw = json.loads(fw_path.read_text(encoding="utf-8")).get("packages", {})

    # Build firmware.json packages keyed by codename
    packages_out: dict[str, Any] = {}
    total_builds = 0

    for dev_id, dev in DEVICES.items():
        codename = dev["codename"]
        pkg = dev["package"]
        if not pkg:
            packages_out[codename] = {
                "deviceId": dev_id,
                "packageName": None,
                "osFamily": dev["osFamily"],
                "builds": [],
            }
            continue

        raw_records = []
        if pkg in ftvdb_data:
            raw_records = ftvdb_data[pkg]["records"]
        elif codename in existing_fw:
            packages_out[codename] = existing_fw[codename]
            total_builds += len(existing_fw[codename].get("builds", []))
            continue

        builds_list: list[dict[str, Any]] = []
        seen_codes: set[str] = set()
        for rec in raw_records:
            full_ver = rec.get("fullVersion") or rec.get("version", "")
            build_code = (rec.get("buildCode") or rec.get("build_code", "")).lstrip("0") or "0"
            version, build_label, build_num = extract_version_parts(full_ver, build_code)
            status, verified, note = classify_build(codename, version, build_num, build_code, fb_builds)
            builds_list.append({
                "buildCode": build_code,
                "buildNumber": build_num,
                "version": version,
                "buildLabel": build_label,
                "fullVersion": full_ver,
                "recorded": rec.get("recorded", ""),
                "status": status,
                "verified": verified,
                "note": note,
            })
            seen_codes.add(build_code)

        # Include documented builds referenced in install guides that are absent from FTVDB
        supplemental: dict[str, list[dict[str, str]]] = {
            "doebrite": [
                {
                    "buildCode": "9698499460",
                    "buildNumber": "4955",
                    "version": "6.5.6.1",
                    "buildLabel": "NS6561/4955N",
                    "fullVersion": "Fire OS 6.5.6.1 (NS6561/4955N)",
                    "recorded": "echo-mt8167-installer",
                }
            ],
            "donut": [
                {
                    "buildCode": "2315741060",
                    "buildNumber": "1895",
                    "version": "6.5.2.9",
                    "buildLabel": "NS6529/1895",
                    "fullVersion": "Fire OS 6.5.2.9 (NS6529/1895)",
                    "recorded": "firebreak",
                },
                {
                    "buildCode": "3725203076",
                    "buildNumber": "2582",
                    "version": "6.5.3.7",
                    "buildLabel": "NS6537/2582",
                    "fullVersion": "Fire OS 6.5.3.7 (NS6537/2582)",
                    "recorded": "firebreak",
                },
                {
                    "buildCode": "4262172292",
                    "buildNumber": "2966",
                    "version": "6.5.4.1",
                    "buildLabel": "NS6541/2966",
                    "fullVersion": "Fire OS 6.5.4.1 (NS6541/2966)",
                    "recorded": "firebreak",
                },
            ],
        }
        for sup in supplemental.get(codename, []):
            if sup["buildCode"] not in seen_codes:
                status, verified, note = classify_build(
                    codename, sup["version"], sup["buildNumber"], sup["buildCode"], fb_builds
                )
                builds_list.append({**sup, "status": status, "verified": verified, "note": note})

        total_builds += len(builds_list)
        packages_out[codename] = {
            "deviceId": dev_id,
            "packageName": pkg,
            "osFamily": dev["osFamily"],
            "builds": builds_list,
        }

    devices_payload = {
        "metadata": {
            "schemaVersion": 1,
            "lastUpdated": today,
            "deviceCount": len(DEVICES),
            "sources": SOURCES,
        },
        "devices": DEVICES,
    }
    firmware_payload = {
        "metadata": {
            "schemaVersion": 1,
            "lastUpdated": today,
            "packageCount": len(packages_out),
            "totalBuilds": total_builds,
            "sources": SOURCES,
        },
        "packages": packages_out,
    }
    jailbreaks_payload = {
        "metadata": {
            "schemaVersion": 1,
            "lastUpdated": today,
            "jailbreakCount": len(JAILBREAKS),
            "sources": SOURCES,
        },
        "jailbreaks": JAILBREAKS,
    }

    (DATA_DIR / "devices.json").write_text(json.dumps(devices_payload, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "firmware.json").write_text(json.dumps(firmware_payload, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "jailbreaks.json").write_text(json.dumps(jailbreaks_payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(DEVICES)} devices, {total_builds} firmware builds, {len(JAILBREAKS)} jailbreaks.")


if __name__ == "__main__":
    main()
