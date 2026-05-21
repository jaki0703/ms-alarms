"""Build deployments.yaml + prometheus-mcp/deployments.json from live Prometheus
location label values. Run from C:\\Users\\jvrbanjac\\ms-alarms-app."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

import yaml

with open("loc.json") as fh:
    locs = json.load(fh)["data"]

MS_PREFIX = {
    "sgate", "sbdx", "a2px", "firewall", "kdd", "fcdx",
    "oandm", "smsc", "hub", "classifier", "igate", "ipp",
}


def strip_service(loc: str) -> str | None:
    parts = loc.split("-", 1)
    if len(parts) < 2:
        return None
    service, rest = parts
    if service not in MS_PREFIX:
        return None
    return re.sub(r"-(elk|smpp|ss7|prometheus-hosts|mkt|ceb)$", "", rest)


groups: dict[str, set[str]] = defaultdict(set)
for loc in locs:
    dep = strip_service(loc)
    if not dep:
        continue
    if any(b in dep.lower() for b in ("test", "dev", "honeypot", "localhost", "poc")):
        continue
    groups[dep].add(loc)

APAC = {
    "ph", "kh", "id", "my", "vn", "th", "la", "mn", "bd", "bn",
    "in", "pk", "lk", "tw", "jp", "kr", "au", "nz", "fj", "tl", "np",
}
AMER = {
    "us", "ca", "mx", "br", "cl", "ar", "co", "pe", "bo", "ve",
    "py", "sv", "ec", "do", "ht", "jm", "tt", "bb", "gy", "vi",
}
EMEA = {
    "ng", "et", "sn", "gw", "za", "cm", "ma", "dz", "mu", "bj",
    "am", "qa", "iq", "bg", "rs", "fr", "gr", "tn", "sa", "om",
    "ye", "ae", "jo", "lb", "ps", "il", "tr", "az", "uz", "kz",
    "kg", "tj", "ge", "md", "ua", "by", "si", "hr", "ba", "mk",
    "al", "me", "xk", "ke", "tz", "rw", "ug", "gh", "ml", "ne", "ci",
}


def region_of(dep: str) -> str:
    cc = dep.split("-")[0]
    if cc in APAC: return "apac"
    if cc in AMER: return "amer"
    if cc in EMEA: return "emea"
    name = dep.lower()
    if any(t in name for t in ("robi", "teletalk", "awcc", "indo",
                                "smart-cambodia", "unn", "tlf", "ooredoomya")):
        return "apac"
    if any(t in name for t in ("btl", "womcl", "persoarg", "entel",
                                "iristel", "movilnet")):
        return "amer"
    if any(t in name for t in ("libyana", "mtn", "orange", "rain",
                                "expresso", "tuntel", "mauritius", "ooredoo")):
        return "emea"
    return "apac"


keep = {d: ls for d, ls in groups.items() if len(ls) >= 3}

overrides = {
    "ph-smart": ("smart-ph", "Smart Philippines", "top6"),
    "indo": ("indosat", "IOH Indonesia", "top6"),
    "et-ethio": ("ethio", "Ethio Telecom", "top6"),
    "iq-korek": ("korek", "Korek Iraq", "top6"),
    "nl-mtn": ("mtn-hub", "MTN Hub", "top6"),
    "qa-vodafone": ("vodafone-qatar", "Vodafone Qatar", "tier3"),
    "ma-orange": ("orange-morocco", "Orange Morocco", "tier3"),
    "cd-orange": ("orange-drc", "Orange DRC", "tier3"),
    "cm-orange": ("orange-cameroon", "Orange Cameroon", "tier3"),
    "cm-orange-mkp": ("orange-cameroon-mkp", "Orange Cameroon MKP", "tier3"),
    "cm-orange-ndg": ("orange-cameroon-ndg", "Orange Cameroon NDG", "tier3"),
    "rs-yettel": ("yettel-serbia", "Yettel Serbia", "tier3"),
    "za-rain": ("rain", "Rain South Africa", "tier3"),
    "tn-tuntel": ("tuntel", "Tunisia Tuntel", "tier3"),
    "ve-movilnet": ("movilnet", "Movilnet Venezuela", "tier3"),
    "py-personal-fdo": ("personal-paraguay", "Personal Paraguay", "tier3"),
    "py-personal-cde": ("personal-paraguay-cde", "Personal Paraguay CDE", "tier3"),
    "am-team": ("telecom-armenia", "Telecom Armenia", "tier3"),
    "mu-telecom": ("mauritius-telecom", "Mauritius Telecom", "tier3"),
    "uz-bline": ("beeline-uzbekistan", "Beeline Uzbekistan", "tier3"),
    "robi": ("robi", "Robi Bangladesh", "tier3"),
    "bj-mtn": ("mtn-benin", "MTN Benin", "tier3"),
    "sn-free": ("free-senegal", "Free Senegal", "tier3"),
    "sn-expresso": ("expresso-senegal", "Expresso Senegal", "tier3"),
    "bg-yettel": ("yettel-bulgaria", "Yettel Bulgaria", "tier3"),
    "kh-smart": ("smart-cambodia", "Smart Cambodia", "tier3"),
    "bn-unn": ("unn-brunei", "UNN Brunei", "tier3"),
    "btl": ("btl", "BTL Belize", "tier3"),
    "libyana": ("libyana", "Libyana Libya", "tier3"),
    "awcc": ("awcc", "AWCC Afghanistan", "tier3"),
    "teletalk": ("teletalk", "TeleTalk Bangladesh", "tier3"),
    "ooredoomya": ("ooredoo-myanmar", "Ooredoo Myanmar", "tier3"),
    "dz-ooredoo": ("ooredoo-algeria", "Ooredoo Algeria", "tier3"),
    "gw-orange": ("orange-gw", "Orange Guinea-Bissau", "tier3"),
    "usa-atni": ("atni-usa", "ATNI USA", "tier3"),
    "uk-mtn": ("mtn-uk", "MTN UK", "tier3"),
    "sa-openserve": ("openserve-sa", "Openserve SA", "tier3"),
    "fra": ("fra", "France", "tier3"),
    "entel": ("entel-pe", "Entel Peru", "tier3"),
    "bo-entel": ("entel-bo", "Entel Bolivia", "tier3"),
    "persoarg": ("personal-arg", "Personal Argentina", "tier3"),
    "womcl": ("wom-chile", "WOM Chile", "tier3"),
    "sv-tlf": ("telefonica-elsalvador", "Telefonica El Salvador", "tier3"),
    "ca-iristel": ("iristel-ca", "Iristel Canada", "tier3"),
    "gr-cosmote": ("cosmote-gr", "Cosmote Greece", "tier3"),
    "ph-smart-mkt": ("smart-ph-mkt", "Smart PH Makati", "tier3"),
    "p4-ny2-uw": ("p4-ny2-uw", "P4 NY2 UW", "tier3"),
    "usa-atni-bm": ("atni-usa-bm", "ATNI USA BM", "tier3"),
}

final: dict[str, dict] = {}
for raw_id in sorted(keep):
    if raw_id in overrides:
        wid, friendly, project = overrides[raw_id]
    else:
        wid, friendly, project = raw_id, raw_id, "tier3"
    final[wid] = {
        "name": friendly,
        "region": region_of(raw_id),
        "project": project,
        "location_re": "(" + "|".join(sorted(keep[raw_id])) + ")",
    }

print(f"final: {len(final)} deployments")

loc_map = {wid: v["location_re"] for wid, v in final.items()}
with open("prometheus-mcp/deployments.json", "w") as fh:
    json.dump(loc_map, fh, indent=2)

deployments_yaml = {"deployments": {}}
for wid, v in sorted(final.items()):
    servers = []
    if wid == "smart-ph":
        servers.append({
            "name": "smart-ph-grafana",
            "type": "grafana",
            "url": "https://ph-smart-grafana.ib-inet.com",
            "auth_env": "SMART_PH_GRAFANA_TOKEN",
            "tools": ["get_firing_alerts"],
        })
    if wid == "indosat":
        servers.append({
            "name": "indosat-a2px",
            "url": "http://localhost:9000/mcp/indosat/a2px",
            "auth_env": "INDOSAT_A2PX_MCP_TOKEN",
            "tools": ["get_firing_alerts"],
        })
    servers.append({
        "name": f"{wid}-prometheus",
        "url": f"http://localhost:9100/mcp/{wid}",
        "auth_env": "PROM_MCP_TOKEN",
        "tools": ["get_firing_alerts"],
    })
    deployments_yaml["deployments"][wid] = {
        "name": v["name"],
        "region": v["region"],
        "project": v["project"],
        "mcp_servers": servers,
    }

with open("api/app/deployments.yaml", "w") as fh:
    yaml.safe_dump(deployments_yaml, fh, sort_keys=False, default_flow_style=False, width=120)
print("wrote prometheus-mcp/deployments.json and api/app/deployments.yaml")

print("\nby region:", dict(Counter(v["region"] for v in final.values())))
print("by project:", dict(Counter(v["project"] for v in final.values())))
