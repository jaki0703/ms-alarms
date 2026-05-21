export type Person = {
  name: string;
  slug: string; // used as view name
  team: string;
  deployments: string[]; // deployment IDs from deployments.yaml
};

// Non-tester MS team members mapped to deployment IDs present in our system.
// Source: https://confluence.infobip.com/spaces/MS/pages/367909014/
export const PEOPLE: Person[] = [
  // ── Team Marco Polo ──────────────────────────────────────────────────────
  {
    name: "Alen",
    slug: "alen",
    team: "Marco Polo",
    deployments: ["smart-ph", "smart-ph-mkt"],
  },
  {
    name: "Febi",
    slug: "febi",
    team: "Marco Polo",
    // Telenor PK, BSNL India, DTAC Thailand — not in system yet
    deployments: [],
  },
  {
    name: "Yuridyo",
    slug: "yuridyo",
    team: "Marco Polo",
    deployments: ["indosat", "unn-brunei", "teletalk"],
  },
  {
    name: "Fikri",
    slug: "fikri",
    team: "Marco Polo",
    // Maxis MY, Vodafone Fiji — not in system; Smart Cambodia is
    deployments: ["smart-cambodia"],
  },

  // ── Team Columbus ─────────────────────────────────────────────────────────
  {
    name: "Angela",
    slug: "angela",
    team: "Columbus",
    // Digicel, Telefonica VE, Union Wireless — not in system
    deployments: ["movilnet", "atni-usa", "atni-usa-bm", "entel-bo"],
  },
  {
    name: "Anton",
    slug: "anton",
    team: "Columbus",
    // HOT Mobile IL, Partner IL — not in system
    deployments: ["korek", "beeline-uzbekistan"],
  },
  {
    name: "Francisco",
    slug: "francisco",
    team: "Columbus",
    // Movistar Peru — not in system
    deployments: ["entel-pe", "personal-arg", "personal-paraguay", "personal-paraguay-cde", "wom-chile"],
  },
  {
    name: "Laura",
    slug: "laura",
    team: "Columbus",
    // CNT Ecuador — not in system
    deployments: ["btl", "telefonica-elsalvador", "entel-bo"],
  },

  // ── Team Tesla ────────────────────────────────────────────────────────────
  {
    name: "Kristina",
    slug: "kristina",
    team: "Tesla",
    // ByTel France — not in system yet
    deployments: [],
  },
  {
    name: "Azra",
    slug: "azra",
    team: "Tesla",
    // AWCC Afghanistan, Jordan Umniah, GO Malta — not in system
    deployments: ["libyana"],
  },
  {
    name: "Merima",
    slug: "merima",
    team: "Tesla",
    // BTC Botswana, Asiacell Iraq — not in system
    deployments: ["expresso-senegal", "orange-gw", "ooredoo-algeria"],
  },
  {
    name: "Lora",
    slug: "lora",
    team: "Tesla",
    deployments: ["orange-cameroon", "orange-cameroon-mkp", "orange-cameroon-ndg", "yettel-bulgaria", "tuntel"],
  },
  {
    name: "Jakov",
    slug: "jakov",
    team: "Tesla",
    // mTel Montenegro, MTN Cameroon — not in system
    deployments: ["mtn-benin", "mauritius-telecom", "free-senegal"],
  },
  {
    name: "Mina",
    slug: "mina",
    team: "Tesla",
    // Etisalat Egypt — not in system
    deployments: ["orange-morocco", "orange-drc", "rain"],
  },
  {
    name: "Mirko",
    slug: "mirko",
    team: "Tesla",
    deployments: ["mtn-hub", "cosmote-gr"],
  },
  {
    name: "Matija",
    slug: "matija",
    team: "Tesla",
    deployments: ["vodafone-qatar"],
  },
];

export const TEAMS = [...new Set(PEOPLE.map((p) => p.team))];
