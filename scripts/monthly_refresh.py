#!/usr/bin/env python3
"""Monthly VAT & refund rules review report for Europe-Travel-Watch-Duty-Free-Calculator.

Fetches official European Central Bank (ECB) daily euro reference rates
(https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml), reads the
currently configured COUNTRY_FACTS and LAST_UPDATED from script.js, and
outputs a Markdown verification checklist with official tax-authority links.
"""
from __future__ import annotations

import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
SCRIPT_PATH = Path("script.js")
REPORT_PATH = Path("monthly_report.md")


def fetch_ecb_rates() -> tuple[str, dict[str, float]]:
    req = urllib.request.Request(ECB_URL, headers={"User-Agent": "monthly-data-refresh/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    cube_time = None
    rates: dict[str, float] = {}
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "Cube" and "time" in elem.attrib:
            cube_time = elem.attrib["time"]
        elif tag == "Cube" and "currency" in elem.attrib and "rate" in elem.attrib:
            rates[elem.attrib["currency"]] = float(elem.attrib["rate"])
    if not cube_time or not {"USD", "CHF", "CNY", "GBP"}.issubset(rates):
        raise ValueError(f"Incomplete ECB feed (time={cube_time}, keys={len(rates)})")
    return cube_time, rates


def main() -> int:
    today = date.today().isoformat()
    ecb_date, rates = fetch_ecb_rates()

    script_txt = SCRIPT_PATH.read_text(encoding="utf-8")
    m_date = re.search(r'var LAST_UPDATED = "([^"]+)";', script_txt)
    last_updated = m_date.group(1) if m_date else "unknown"

    countries = re.findall(
        r'\{\s*id:\s*"([^"]+)",\s*currency:\s*"([^"]+)",\s*vat:\s*([0-9.]+),\s*refund:\s*([0-9.]+)\s*\}',
        script_txt,
    )
    rows = [
        f"| `{cid}` | `{curr}` | `{vat}%` | `{refund}%` | [ ] Verified |"
        for cid, curr, vat, refund in countries
        if cid != "custom"
    ]

    report = f"""## Europe-Travel-Watch-Duty-Free-Calculator — Monthly VAT & FX Review ({today[:7]})

**Last `LAST_UPDATED` in `script.js`:** `{last_updated}`
**ECB Reference Date:** `{ecb_date}` ([official XML feed]({ECB_URL}))

### Current Configured Rates (`script.js`)
| Country | Currency | Standard VAT | Est. Cash Refund | Status |
| --- | --- | ---: | ---: | --- |
""" + "\n".join(rows) + f"""

### Live ECB Reference Rates (`{ecb_date}`)
| Pair | Rate |
| --- | ---: |
| `1 EUR → CHF` | `{rates['CHF']:.4f}` |
| `1 EUR → USD` | `{rates['USD']:.4f}` |
| `1 EUR → GBP` | `{rates['GBP']:.4f}` |
| `1 EUR → CNY` | `{rates['CNY']:.4f}` |

### Official Verification Sources
- [ ] **Switzerland (CH 8.1%):** [ESTV VAT rates](https://www.estv.admin.ch/en/vat-rates-switzerland) · [BAZG Customs](https://www.bazg.admin.ch/bazg/en/home.html) (check any pending parliamentary/referendum proposals, e.g., army-funding +0.2 pp debate).
- [ ] **EU (FR 20%, IT 22%, DE 19%, ES 21%):** [European Commission VAT Rates](https://taxation-customs.ec.europa.eu/taxation/vat/vat-directive/vat-rates_en) · minimum refund thresholds & operator fee ranges.
- [ ] **United Kingdom (UK 20%, 0% refund):** Confirm whether the UK VAT Retail Export Scheme remains abolished at [gov.uk](https://www.gov.uk/tax-on-shopping).
- [ ] Update `LAST_UPDATED` in `script.js` once verified (keeping all disclaimers intact).

> Note: This workflow never modifies statutory VAT rates automatically; every legal tax-rate change requires official-source verification before editing `script.js`.
"""
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"ecb_date={ecb_date}\n")
            f.write(f"month={today[:7]}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
