#!/usr/bin/env python3
"""Match published service manuals to motorcycle model pages.

The existing curated associations in data/wiki-associations.json are preserved
verbatim.  New associations are generated from the curated rules below, with
model-record year filtering so a manual only lands on the generation(s) it
covers.  Ambiguous manuals (and manuals for models absent from the registry)
remain unassigned and their model pages show "In progress".
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent

# Manuals that are not workshop/service manuals for a motorcycle model.
# Owners, diagnostics, troubleshooting, parts/common/generic and setup sheets
# are intentionally excluded from model coverage.
EXCLUDED = {
    "buell-2008-xb-electrical-diagnostics-7e242bf0-service",
    "harley-davidson-harley-davidson-2008-touring-electrical-diagnostics-7cc03fcc-service",
    "harley-davidson-harley-davidson-2008-electrical-diagnostics-6a9afb66-service",
    "harley-davidson-harley-davidson-2013-electrical-diagnostic-9bf9e5e7-service",
    "harley-davidson-harley-davidson-2011road-glide-edm-a96a078d-service",
    "harley-davidson-h-d-oem-numbers-5d344361-service",
    "harley-davidson-harley-davidson-pre-delivery-and-set-up-2005-4e7ab510-service",
    "harley-davidson-harley-davidson-sportster-troubleshooting-cycletech-09187ef6-service",
    "honda-common-fd4f33cd-service",
    "honda-common-maintenance-3df998ad-service",
    "honda-common-84365149-service",
    "honda-honda-125-185-200-engine-spec-d7f203eb-service",
    "honda-for-all-moto-common-parts-49850a57-service",
    "kasea-skyhawk-mini-50-d161de6a-service",
    "triumph-data-sheets-2016-cd59601f-service",
    "screamin-eagle-xl1200s-race-ignition-system-55b9de89-service",
    "honda-honda-99-04-trx400ex-svc-2a051769-service",
    "unknown-gy6-final-325a416a-service",
    "unknown-gy6-50cc-38044e8e-service",
}

# Explicit manual -> model_group mappings.  Groups are expanded to the model
# records that overlap the manual's year range.  Where a manual explicitly
# names a model whose registry year range is narrower than the manual edition,
# use MANUAL_RECORDS below to include the record directly.
MANUAL_GROUPS: dict[str, list[str]] = {
    # Aprilia
    "aprilia-rsv-mille-2002-59b1f7e3-service": ["aprilia-rsv-1000-r"],
    "aprilia-sport-city-125-200-2004-4a97ecd8-service": ["aprilia-200-sportcity"],
    "aprilia-pegaso-655-95-engine-2a46c10d-service": ["aprilia-650-pegaso"],

    # BMW
    "bmw-c1-eng-77a6df4b-service": ["bmw-c1-125", "bmw-c1-200"],
    "bmw-f650cs-eng-138bc4e8-service": ["bmw-f-650-cs-scarver"],
    "bmw-k1100lt-k1100rs-e70b6258-service": ["bmw-k1100-1100-lt-se", "bmw-k1100-1100-rs"],
    "bmw-k1100lt-k1100rs-service-service": ["bmw-k1100-1100-lt-se", "bmw-k1100-1100-rs"],
    "bmw-k1100lt-rs-99-b00ff142-service": ["bmw-k1100-1100-lt-se"],
    "bmw-k1100lt-rs-99-service-service": ["bmw-k1100-1100-lt-se"],
    "bmw-k1100rt-r1100rs-r850-1100gs-r850-1100r-596ebae8-service": [
        "bmw-r-1100-rt-cast-wheels", "bmw-r-1100-rt-spoke-wheels", "bmw-r1100-1100-rs",
        "bmw-r-850-gs", "bmw-r-1100-gs", "bmw-r-850-r",
        "bmw-r-1100-r-cast-wheels", "bmw-r-1100-r-spoke-wheels",
    ],
    "bmw-r1100-850-93-00-bmw-a561ca1d-service": [
        "bmw-r-1100-rt-cast-wheels", "bmw-r-1100-rt-spoke-wheels", "bmw-r1100-1100-rs",
        "bmw-r-850-gs", "bmw-r-1100-gs", "bmw-r-850-r",
        "bmw-r-1100-r-cast-wheels", "bmw-r-1100-r-spoke-wheels",
    ],
    "bmw-r1100-850-93-00-bmw-service-service": [
        "bmw-r-1100-rt-cast-wheels", "bmw-r-1100-rt-spoke-wheels", "bmw-r1100-1100-rs",
        "bmw-r-850-gs", "bmw-r-1100-gs", "bmw-r-850-r",
        "bmw-r-1100-r-cast-wheels", "bmw-r-1100-r-spoke-wheels",
    ],
    "bmw-r1100-rt-rs-gs-r-00-e672f049-service": [
        "bmw-r-1100-rt-cast-wheels", "bmw-r-1100-rt-spoke-wheels", "bmw-r1100-1100-rs",
        "bmw-r-1100-gs", "bmw-r-1100-r-cast-wheels", "bmw-r-1100-r-spoke-wheels",
    ],
    "bmw-k75-k100-2v-maual-en-b4c5d0fa-service": [
        "bmw-k75-750", "bmw-k75-750-c", "bmw-k75-750-rt", "bmw-k75-750-s-c",
        "bmw-k100-1000-lt", "bmw-k100-1000-lt-abs",
        "bmw-k100-1000-rs-abs", "bmw-k100-1000-rs-rt",
    ],
    "bmw-k1200lt-1c4cf664-service": ["bmw-k-1200-lt", "bmw-k-1200-lt-with-integral-abs"],
    "bmw-k1200lt-service-service": ["bmw-k-1200-lt", "bmw-k-1200-lt-with-integral-abs"],
    "bmw-r1100s-2156197f-service": [
        "bmw-r-1100-s", "bmw-r-1100-s-with-integral-abs", "bmw-r-1100-s-without-integral-abs",
    ],
    "bmw-r1100s-service-service": [
        "bmw-r-1100-s", "bmw-r-1100-s-with-integral-abs", "bmw-r-1100-s-without-integral-abs",
    ],
    "bmw-r1150gs-2000-200a0cc4-service": ["bmw-r-1150-gs"],
    "bmw-r1150gs-2000-service-service": ["bmw-r-1150-gs"],
    "bmw-r1150gs-0e68b631-service": [
        "bmw-r-1150-gs", "bmw-r-1150-gs-adventurer-tokico-cal", "bmw-r-1150-gs-brembo-cal",
    ],
    "bmw-r1150gs-service-service": [
        "bmw-r-1150-gs", "bmw-r-1150-gs-adventurer-tokico-cal", "bmw-r-1150-gs-brembo-cal",
    ],
    "bmw-r1200c-fb2589bb-service": [
        "bmw-r-1200-c", "bmw-r-1200-c-classic", "bmw-r-1200-c-independent", "bmw-r-1200-c-montauk",
    ],
    "bmw-r850c-r1200c-eng-60e6d52e-service": [
        "bmw-r-850-c", "bmw-r-1200-c", "bmw-r-1200-c-classic",
        "bmw-r-1200-c-independent", "bmw-r-1200-c-montauk",
    ],
    "bmw-r850c-r1200c-eng-service-service": [
        "bmw-r-850-c", "bmw-r-1200-c", "bmw-r-1200-c-classic",
        "bmw-r-1200-c-independent", "bmw-r-1200-c-montauk",
    ],
    "bmw-k1-k100-rs-4v-werkstatthandbuch-deutsch-4c14400c-service": [
        "bmw-k1-1000", "bmw-k100-1000-rs",
    ],

    # Buell
    "buell-2009-xb-0e53c90c-service": [
        "buell-xb9r-984-firebolt", "buell-xb9s-984-lightning", "buell-xb9sx-984-cityx",
        "buell-xb12r-1200-firebolt", "buell-xb12s-1200-lightning", "buell-xb12scg-1200-lightning",
        "buell-xb12ss-1200-lightning-long", "buell-xb12stt-1200-super-tt",
        "buell-xb12x-1200-ulysses",
    ],
    "buell-ulysses-2006-a0f88837-service": ["buell-xb12x-1200-ulysses"],

    # Cagiva
    "cagiva-navigator-585b7903-service": ["cagiva-1000-navigator-t"],
    "cagiva-350-500-t4-350r-350e-500e-8bf68952-service": [
        "cagiva-t4-350-r", "cagiva-t4-500-e",
    ],

    # Derbi
    "derbi-aprilia-125cc-engine-9a93d7c0-service": [
        "derbi-125-senda-r-4t", "derbi-125-senda-x-treme-sm-4t", "derbi-125-mulhacen",
    ],

    # Honda
    "honda-1997-cr125-7928fe27-service": ["honda-cr-125-r"],
    "honda-crf1000l-werkstatthandbuch-englisch-7f290a05-service": [
        "honda-crf-1000-l-africa-twin",
    ],
    "honda-crf250l-crf250rallye-2017-2020-61kzz52-dae98310-service": [
        "honda-crf-250-l-abs", "honda-crf-250-rally",
    ],
    "honda-vfr-750f-90-96-785843c5-service": ["honda-vfr-750-f"],
    "honda-vfr-750f-90-96-0aa58797-service": ["honda-vfr-750-f"],
    "honda-vfr800-vtec-2002-0b331fb3-service": [
        "honda-vfr-800-fi-interceptor-abs", "honda-vfr-800-interceptor",
    ],
    "honda-vtr1000f-honda-ocr-c3f08831-service": ["honda-vtr-1000-super-hawk"],
    "honda-magna-vf750c-1994-2003-9eaeeed2-service": ["honda-vf-750-c-cd-magna"],
    "honda-magna-vf750c-1994-2001-manua-70718cff-service": ["honda-vf-750-c-cd-magna"],
    "honda-cb1-1100sf-f68074af-service": ["honda-cb-1100-x-11"],
    "honda-cb-600f-c1feec01-service": ["honda-cb-600-hornet-abs"],
    "honda-cbr900rr-96-98-e754d295-service": ["honda-cbr-900-rr-fireblade"],
    "honda-nss250-321ac315-service": ["honda-nss-250-reflex"],
    "honda-reparaturhandbuch-honda-xl250s-78-81-xl250r-82-83-14d97cbc-service": [
        "honda-xl-250", "honda-xl-250-s", "honda-xl-250-r",
    ],
    "honda-shop-c-70-80-82-955af369-service": ["honda-c-70-all-models"],
    "honda-honda-ct70-shop-1-1dc6d557-service": ["honda-ct-70"],
    "honda-honda-ct70-shop-2-cbb81fad-service": ["honda-ct-70"],
    "honda-honda-ct70-shop-3-913d631e-service": ["honda-ct-70"],
    "honda-honda-ct70-shop-4-8535f7de-service": ["honda-ct-70"],
    "honda-xr400-034e14b4-service": ["honda-xr-400-r"],
    "honda-cm400-1978-1981-38f4a9f9-service": [
        "honda-cm-400-a-t-tz", "honda-cm-400-c", "honda-cm-400-e", "honda-cm-400-t",
    ],
    "honda-crf250r-2018-2021-crf250-1-668c5eb6-service": ["honda-crf-250-r"],

    # Husaberg handled by group rule below.
    # Indian
    "indian-motorcycle-2015-2017-scout-scout-sixty-59343e34-service": [
        "indian-scout", "indian-scout-sixty",
    ],

    # Kymco
    "kymco-people-s-50-125-200-c35f1380-service": [
        "kymco-50-people", "kymco-125-people", "kymco-s-125-people", "kymco-s-200-people",
    ],
    "kymco-super-8-50-9ee21f37-service": ["kymco-50-super-8"],
    "kymco-xciting-500-2a3256a5-service": [
        "kymco-500-xciting", "kymco-500-xciting-i-evo-abs", "kymco-500-xciting-r-abs",
    ],
    "kymco-zx50-88fc7298-service": ["kymco-zx-50-super-fever"],
    "kymco-downtown-350i-ba189675-service": ["kymco-350-new-downtown"],

    # Malaguti
    "malaguti-f-10-866a5acd-service": ["malaguti-f-10-50", "malaguti-f-10-50-jet-line"],
    "malaguti-f-12-79f5bc8f-service": [
        "malaguti-f-12-50-phantom", "malaguti-f-12-50-phantom-a-c",
    ],
    "malaguti-f-15-deedc27f-service": [
        "malaguti-f-15-50-fire-fox", "malaguti-f-15-50-fire-fox-l-c",
    ],
    "malaguti-madison-250-2fe294cd-service": ["malaguti-250-madison"],
    "malaguti-yesterday-d4f9789a-service": ["malaguti-50-yesterday"],

    # MV Agusta
    "mv-agusta-f3-48f84e07-service": [
        "mv-agusta-f3-675", "mv-agusta-f3-675-rc", "mv-agusta-f3-800",
        "mv-agusta-f3-800-rc", "mv-agusta-f3-800-rr",
    ],

    # Piaggio / Vespa
    "piaggio-vespa-derbi-boulevard-125-150-200-2a36e57b-service": [
        "derbi-125-boulevard", "derbi-150-boulevard",
    ],
    "piaggio-vespa-fly-125-150-4t-6c6ad4f8-service": ["vespa-150-fly"],

    # Royal Enfield
    "royal-enfield-efi-39435fd8-service": [
        "royal-enfield-500-bullet", "royal-enfield-500-classic",
    ],
    "royal-enfield-himalayan-ab209231-service": ["royal-enfield-himalayan-411"],
    "royal-enfield-himalayan-ls-410-e55f7a0d-service": ["royal-enfield-himalayan-411"],
    "royal-enfield-himalayan-euro-iv-vehicule-e96a97fc-service": ["royal-enfield-himalayan-411"],

    # Suzuki
    "suzuki-dl650-k4-557861d5-service": ["suzuki-dl-650-v-strom"],
    "suzuki-v-strom1000-klv-servicemanual-b73ff717-service": ["suzuki-dl-1000-v-strom"],
    "suzuki-vx800-faf15d0c-service": ["suzuki-vx-800-l-p"],
    "suzuki-bandit1200-9349d76e-service": [
        "suzuki-gsf-1200-bandit", "suzuki-gsf-1200-s-bandit",
    ],
    "suzuki-bandit400-8cb74a88-service": ["suzuki-gsf-400-bandit"],
    "suzuki-rmz450-2005-2007-2f7f9459-service": ["suzuki-rm-z-450"],
    "suzuki-tl1000sr-4800a507-service": ["suzuki-tl-1000-s-v-twin"],

    # SYM
    "sym-fiddle-ii-50-sym-series-87f571a9-service": ["sym-50-fiddle"],

    # Triumph
    "triumph-1975-t160-0c350a45-service": ["triumph-750-trident-t160v"],
    "triumph-rocket-iii-2bd7c5a6-service": ["triumph-2300-rocket-iii"],

    # TVS
    "tvs-14-de-servicio-tvs-raider-125-27-04-2022-compress-96e138c3-service": [
        "tvs-raider-125",
    ],

    # Unknown make (Gas Gas Wild)
    "unknown-wild-300-de-taller-a74cf38a-service": ["gasgas-300-wild-hp"],
    "unknown-wild-450-de-taller-200f9f87-service": ["gasgas-450-wild-hp"],

    # Victory
    "victory-vision-6192a312-service": ["victory-1731-vision-all-models"],

    # Beta
    "beta-rr-4t-250-400-450-525-215767d5-service": [
        "beta-rr-250", "beta-250-4-t-rev-3", "beta-rr-400-enduro",
        "beta-rr-450-enduro", "beta-rr-525-enduro",
    ],

    # Yamaha
    "yamaha-cg50-b3445d0d-service": ["yamaha-cg-50-a-b-riva-jog"],
    "yamaha-cw50-08f625d2-service": ["yamaha-cw-50-ta-zuma"],
    "yamaha-fazer-fzs1000-2003-supplementary-144346a1-service": ["yamaha-fzs-1000-fazer"],
    "yamaha-fazer-fzs600-2000-supplementary-14122d71-service": ["yamaha-fzs-600-fazer"],
    "yamaha-tdm850-supplementary-for-model-99-08e95ba5-service": ["yamaha-tdm-850"],
    "yamaha-wr250fr-2003-9f1cdb6a-service": ["yamaha-wr-250-f"],
    "yamaha-xc200-55da9da7-service": ["yamaha-xc-200-riva"],
    "yamaha-xp500-34e746c1-service": ["yamaha-xp-500-tmax", "yamaha-xp-500-tmax-tech-max"],
    "yamaha-xt1200zz-2010-a196a6d6-service": [
        "yamaha-xtz-1200-super-tenere", "yamaha-super-t-n-r-1200",
    ],
    "yamaha-xt660r-xt660x-2004-155fcf98-service": ["yamaha-xt-660-r", "yamaha-xt-660-x"],
    "yamaha-xt660x-r-2007-114b8741-service": ["yamaha-xt-660-r", "yamaha-xt-660-x"],
    "yamaha-xt660z-2008tenere-9067a9f2-service": ["yamaha-xt-660-z-tenere"],
    "yamaha-yp400-036c7221-service": ["yamaha-yp-400-majesty"],
    "yamaha-ysr-b4d50b8a-service": ["yamaha-ysr-50"],
    "yamaha-yw125-bcdf1945-service": ["yamaha-yw-125-z", "yamaha-yw-125-zuma"],
    "yamaha-yw50-6932298e-service": ["yamaha-yw-50-zuma"],
    "yamaha-yz-125-2005-79773fae-service": ["yamaha-yz-125"],
    "yamaha-yzf-r15-4c0384e8-service": ["yamaha-yzf-r15-v4"],
    "yamaha-werkstatthandbuch-mt07a-2017-a59f439f-service": ["yamaha-mt-07"],
    "yamaha-werkstatthandbuch-xv1100-99-8397bb56-service": ["yamaha-xv-1100-virago"],
    "yamaha-2001-yz250-n-lc-3677059e-service": ["yamaha-yz-250"],
    "yamaha-2005-yz250-lit-11626-18-34-5c01a9e4-service": ["yamaha-yz-250"],
    "yamaha-yz250fr-2003-3b3070f0-service": ["yamaha-yz-250-f"],
    "yamaha-fz6-ss-ssc-2004-9a0da024-service": ["yamaha-fz6-600", "yamaha-fz6-600-fazer"],
    "yamaha-fz1-whb-2008-s5d0g1-38513a14-service": ["yamaha-fz1-1000-fazer"],
}

# Explicit manual -> model record mappings (for manuals whose explicit model
# name falls outside the registry record's year range, or edge cases).
MANUAL_RECORDS: dict[str, list[str]] = {
    "bmw-k1100lt-rs-99-b00ff142-service": ["bmw-k1100-1100-rs-1993-1996-global"],
    "bmw-k1100lt-rs-99-service-service": ["bmw-k1100-1100-rs-1993-1996-global"],
    "honda-reparaturhandbuch-honda-xl250s-78-81-xl250r-82-83-14d97cbc-service": [
        "honda-xl-250-r-1982-1987-global",
    ],
    "yamaha-werkstatthandbuch-mt07a-2017-a59f439f-service": ["yamaha-mt-07-2018"],
}

# Harley-Davidson family manuals: match family groups with overlapping years.
HARLEY_RULES: dict[str, tuple[str, tuple[int, int] | None]] = {
    # manual id: (family rule, explicit year range or None to infer)
    "harley-davidson-2009-dyna-6ae96afd-service": ("dyna", None),
    "harley-davidson-harley-2001-hd-dyna-with-supp-99481-01-a839b5ab-service": ("dyna", None),
    "harley-davidson-harley-davidson-2011-hd-tour-sm-0b75a624-service": ("touring", None),
    "harley-davidson-harley-davidson-1999-2005-harley-dyna-models-93457acb-service": ("dyna", None),
    "harley-davidson-harley-davidson-2005-flh-flt-touring-models-c40d1828-service": ("touring", None),
    "harley-davidson-harley-davidson-2011-hd-sportster-85d7d285-service": ("sportster", None),
    "harley-davidson-harley-davidson-2018-softail-ecd7b183-service": ("softail", None),
    "harley-davidson-harley-davidson-1986-2003-harley-davidson-xl-xlh-883-1100-1200-sportster-and-wiring": ("sportster", None),
    "harley-davidson-harley-davidson-2013-sportster-29ca1c15-service": ("sportster", None),
    "harley-davidson-harley-davidson-dynaglide-99-05-9f5e4524-service": ("dyna", None),
    "harley-davidson-harley-davidson-softail-00-05-8da1fbc7-service": ("softail", None),
    "harley-davidson-harley-davidson-dyna-2016-3e92fe54-service": ("dyna", None),
    "harley-davidson-harley-davidson-dynaglide-91-98-08efaa74-service": ("dyna", None),
    "harley-davidson-harley-davidson-hd-1984-1998-flh-flht-fxr-fxsb-fxef-a679b374-service": ("flh_fxr_1984", None),
    "harley-davidson-harley-touring-2012-64d77a72-service": ("touring", None),
    "harley-davidson-harley-davidson-softail-2007-9205681e-service": ("softail", None),
    "harley-davidson-harley-davidson-sportster-models-2009-95165fcd-service": ("sportster", None),
    "harley-davidson-harley-davidson-sportster-86-03-01794337-service": ("sportster", None),
    "harley-davidson-harley-davidson-softail-models-2007-0cc960ef-service": ("softail", None),
    "harley-davidson-harley-davidson-v-rod-vrsca-d1589821-service": (
        "specific", ["harley-davidson-vrsca-1130-v-rod"],
    ),
}

SOFTAIL_PREFIXES = (
    "flst", "fxst", "fxcw", "flss", "fxsb", "flde", "flfb", "flhc",
    "flsl", "flsb", "flfbs", "flhcs", "fxbb", "fxbr", "fxfb", "fxlr",
    "fxlrs", "fxlrst", "fxdr", "fxbbs", "fxbrs", "fxfbs",
)
SOFTAIL_GENERIC = {
    "harley-davidson-breakout-2013-present-global",
    "harley-davidson-fat-boy-2013-present-global",
    "harley-davidson-heritage-classic-2018-present-global",
    "harley-davidson-low-rider-s-2020-present-global",
}


def parse_years(text: Any) -> tuple[int, int] | None:
    if text is None:
        return None
    s = str(text).replace("–", "-").replace("—", "-").replace("−", "-")
    if re.search(r"\bunknown\b", s, re.I):
        return None
    present = bool(re.search(r"\bpresent\b", s, re.I))
    yy = [int(y) for y in re.findall(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)", s)]
    if yy:
        start, end = min(yy), max(yy)
        if present:
            end = 9999
        return start, end
    m = re.search(r"(?<![0-9A-Za-z])(?:'|’)?(\d{2})\s*-\s*(?:'|’)?(\d{2})(?![0-9A-Za-z])", s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        cent = lambda x: 2000 + x if x <= 30 else 1900 + x
        y1, y2 = cent(a), cent(b)
        if y2 < y1:
            y1, y2 = y2, y1
        return y1, y2
    m = re.search(r"(?:'|’)(\d{2})(?![0-9A-Za-z])", s)
    if m:
        x = int(m.group(1))
        y = 2000 + x if x <= 30 else 1900 + x
        return y, y
    return None


def code_tokens(value: Any) -> list[str]:
    s = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    s = s.replace("–", "-").replace("—", "-").replace("’", "'")
    s = re.sub(r"([a-z])(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([a-z])", r"\1 \2", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [t for t in s.split() if t]


def year_overlaps(a: tuple[int, int] | None, b: tuple[int, int] | None) -> bool:
    if not a or not b:
        return True
    return not (a[1] < b[0] or b[1] < a[0])


def manual_year(manual: dict[str, Any]) -> tuple[int, int] | None:
    for key in ("years", "model", "title", "source"):
        year = parse_years(manual.get(key))
        if year:
            return year
    return None


def harley_family_match(group_id: str, family: str) -> bool:
    suffix = group_id.removeprefix("harley-davidson-")
    if family == "dyna":
        return (
            suffix.startswith("fxd")
            or group_id == "harley-davidson-street-bob-2013-2016-global"
        )
    if family == "softail":
        return suffix.startswith(SOFTAIL_PREFIXES) or group_id in SOFTAIL_GENERIC
    if family == "sportster":
        return (
            suffix.startswith(("xl-", "xlh-", "xls-", "xlx-", "xlch-", "iron-883", "forty-eight", "nightster", "rh-975-nightster", "rh-1250-sportster", "sportster-s"))
            or "sportster" in suffix
        )
    if family == "touring":
        if suffix.startswith("flh"):
            return not suffix.startswith("flhc")
        return (
            suffix.startswith(("flt", "flrt"))
            or group_id in {
                "harley-davidson-road-glide-2017-present-global",
                "harley-davidson-road-glide-2024-present-global",
                "harley-davidson-road-king-2017-present-global",
                "harley-davidson-street-glide-2017-present-global",
                "harley-davidson-street-glide-2024-present-global",
            }
        )
    if family == "flh_fxr_1984":
        if suffix.startswith("flh"):
            return not suffix.startswith("flhc")
        return suffix.startswith(("fxr", "fxlr", "fxsb", "fxef"))
    return False


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def write_json_if_changed(path: Path, data: Any) -> bool:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def build(root: Path = ROOT, *, dry_run: bool = False) -> dict[str, Any]:
    manuals_path = root / "data" / "service-manuals.json"
    associations_path = root / "data" / "wiki-associations.json"
    models_path = root / "data" / "motorcycles.json"

    manuals_doc = load_json(manuals_path)
    manuals = manuals_doc.get("manuals") or []
    manual_by_id = {m["id"]: m for m in manuals}
    associations_doc = load_json(associations_path)
    existing_associations = associations_doc.get("associations") or []
    existing_manual_ids = {a["manualId"] for a in existing_associations}

    models = load_json(models_path).get("motorcycles") or []
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_id: dict[str, dict[str, Any]] = {}
    for bike in models:
        by_group[bike["model_group"]].append(bike)
        by_id[bike["id"]] = bike

    group_years: dict[str, list[tuple[int, int] | None]] = {}
    for gid, recs in by_group.items():
        group_years[gid] = [parse_years(r.get("year")) for r in recs]

    used_groups: set[str] = set()
    for gids in MANUAL_GROUPS.values():
        used_groups.update(gids)
    missing_groups = sorted(g for g in used_groups if g not in by_group)
    if missing_groups:
        raise SystemExit(f"Unknown model groups: {missing_groups}")

    new_associations: list[dict[str, Any]] = []
    now = datetime.now().astimezone().replace(microsecond=0).isoformat()
    total_records = 0
    manual_report: list[tuple[str, str, list[str]]] = []

    def add_for_manual(manual_id: str, group_ids: Iterable[str] | None = None, record_ids: Iterable[str] | None = None, year_override: tuple[int, int] | None = None) -> list[str]:
        if manual_id in existing_manual_ids:
            return []
        manual = manual_by_id.get(manual_id)
        if not manual:
            raise SystemExit(f"Unknown manual: {manual_id}")
        yr = year_override or manual_year(manual)
        chosen: list[str] = []
        for rid in record_ids or []:
            if rid not in by_id:
                raise SystemExit(f"Unknown model record: {rid}")
            if rid not in chosen:
                chosen.append(rid)
        for gid in group_ids or []:
            yr = year_override or manual_year(manual)
            for rec, rec_yr in zip(by_group[gid], group_years[gid]):
                if year_overlaps(yr, rec_yr):
                    if rec["id"] not in chosen:
                        chosen.append(rec["id"])
        chosen.sort()
        for rid in chosen:
            aid = f"{manual_id}:{rid}"
            existing_ids = {a["id"] for a in existing_associations}
            if aid in existing_ids or any(a["id"] == aid for a in new_associations):
                continue
            new_associations.append({
                "id": aid,
                "manualId": manual_id,
                "motorcycleId": rid,
                "relation": "primary",
                "order": 0,
                "createdAt": now,
                "updatedAt": now,
            })
        manual_report.append((manual_id, "linked", chosen))
        return chosen

    # Explicit group mappings.
    for manual_id, group_ids in MANUAL_GROUPS.items():
        add_for_manual(manual_id, group_ids=group_ids)
    # Explicit record mappings (still can combine with groups above? not needed).
    for manual_id, record_ids in MANUAL_RECORDS.items():
        manual = manual_by_id.get(manual_id)
        if not manual:
            raise SystemExit(f"Unknown manual: {manual_id}")
        add_for_manual(manual_id, record_ids=record_ids)

    # Harley family rules.
    for manual_id, (family, extra) in HARLEY_RULES.items():
        manual = manual_by_id.get(manual_id)
        if not manual:
            raise SystemExit(f"Unknown manual: {manual_id}")
        if family == "specific":
            gids = list(extra or [])
        else:
            yr = manual_year(manual)
            gids = []
            for gid in by_group:
                if not harley_family_match(gid, family):
                    continue
                if any(year_overlaps(yr, r_yr) for r_yr in group_years[gid]):
                    gids.append(gid)
        add_for_manual(manual_id, group_ids=gids)

    # Husaberg 2004 general manual: all Husaberg groups, filtered to 2004.
    add_for_manual(
        "husaberg-04-general-d7a06b73-service",
        group_ids=[g for g in by_group if g.startswith("husaberg-")],
        year_override=(2004, 2004),
    )

    # Fallback exact matcher for future additions (only exact token matches).
    NOISE = {"service", "manual", "repair", "workshop", "supplement", "supplementary",
             "werkstatthandbuch", "reparaturhandbuch", "eng", "engine", "shop", "model",
             "german", "deutsch", "englisch", "english", "ital", "italian", "ocr"}
    MAKE_ALIASES = {"Morini": ["Moto Morini"], "Piaggio": ["Piaggio", "Vespa"],
                    "Vespa": ["Vespa", "Piaggio"], "Unknown": ["GasGas"]}
    all_group_tokens = {gid: code_tokens(by_group[gid][0]["model"]) for gid in by_group}
    for manual in manuals:
        mid = manual["id"]
        if mid in existing_manual_ids or mid in EXCLUDED:
            continue
        if any(row[0] == mid for row in manual_report):
            continue
        make = manual.get("manufacturer")
        makes = MAKE_ALIASES.get(make, [make])
        makes = [m for m in makes if any(b["make"] == m for b in models)]
        if not makes:
            continue
        yr = manual_year(manual)
        raw_model = str(manual.get("model") or "")
        # remove years/codes from the manual model string
        cleaned = re.sub(r"(?<![0-9])19\d{2}\s*[-–/]\s*(?:19|20)?\d{2,4}(?!\d)", " ", raw_model)
        cleaned = re.sub(r"(?<![0-9])(?:19|20)\d{2}(?!\d)", " ", cleaned)
        cleaned = re.sub(r"(?<![0-9A-Za-z])(?:'|’)?\d{2}\s*-\s*(?:'|’)?\d{2}(?![0-9A-Za-z])", " ", cleaned)
        cleaned = re.sub(r"(?:'|’)\d{2}(?![0-9A-Za-z])", " ", cleaned)
        parts = re.split(r"\s*(?:/|&|;|\+|\band\b)\s*", cleaned)
        candidates = []
        for part in parts:
            toks = [t for t in code_tokens(part) if t not in NOISE]
            if toks:
                candidates.append(toks)
        if not candidates:
            continue
        matched_groups = []
        for gid, recs in by_group.items():
            if recs[0]["make"] not in makes:
                continue
            gt = all_group_tokens[gid]
            if not any(toks == gt or sorted(toks) == sorted(gt) for toks in candidates):
                continue
            if any(year_overlaps(yr, r_yr) for r_yr in group_years[gid]):
                matched_groups.append(gid)
        if matched_groups:
            add_for_manual(mid, group_ids=matched_groups)

    # Combine associations preserving existing order.
    final_associations = list(existing_associations)
    existing_ids = {a["id"] for a in final_associations}
    for assoc in sorted(new_associations, key=lambda a: (a["manualId"], a["motorcycleId"])):
        if assoc["id"] not in existing_ids:
            final_associations.append(assoc)
            existing_ids.add(assoc["id"])

    linked_manual_ids = {a["manualId"] for a in final_associations}
    status_changes = 0
    for manual in manuals:
        expected = "linked" if manual["id"] in linked_manual_ids else "pending"
        if manual.get("associationStatus") != expected:
            manual["associationStatus"] = expected
            status_changes += 1

    if associations_doc.get("associations") != final_associations:
        associations_doc["associations"] = final_associations
    if not dry_run:
        write_json_if_changed(associations_path, associations_doc)
        write_json_if_changed(manuals_path, manuals_doc)

    # Summary.
    manual_assoc_counts: dict[str, int] = defaultdict(int)
    model_assoc_counts: dict[str, int] = defaultdict(int)
    for assoc in final_associations:
        manual_assoc_counts[assoc["manualId"]] += 1
        model_assoc_counts[assoc["motorcycleId"]] += 1

    print(f"manuals={len(manuals)} existing_associations={len(existing_associations)} "
          f"new_associations={len(new_associations)} total_associations={len(final_associations)}")
    print(f"linked_manuals={len(linked_manual_ids)} unlinked_manuals={len(manuals) - len(linked_manual_ids)} "
          f"linked_models={len(model_assoc_counts)} models_without_manual={len(by_id) - len(model_assoc_counts)} "
          f"status_changes={status_changes}")
    print(f"excluded_manuals={len(EXCLUDED & set(manual_by_id))}")

    report = []
    for manual in sorted(manuals, key=lambda m: m["id"]):
        assoc_count = manual_assoc_counts.get(manual["id"], 0)
        report.append({
            "manual_id": manual["id"],
            "manufacturer": manual.get("manufacturer", ""),
            "model": manual.get("model", ""),
            "years": manual.get("years", ""),
            "association_status": manual.get("associationStatus", ""),
            "associated_models": assoc_count,
            "excluded": manual["id"] in EXCLUDED,
        })
    return {
        "new_associations": len(new_associations),
        "total_associations": len(final_associations),
        "linked_manuals": len(linked_manual_ids),
        "linked_models": len(model_assoc_counts),
        "report": report,
        "associations": final_associations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    build(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
