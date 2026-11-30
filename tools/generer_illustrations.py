"""Génère les illustrations SVG des familles de pièces.

Ces visuels servent d'image par défaut dans la recherche de pièces. Une photo
réelle peut être uploadée depuis l'application et remplace l'illustration.
"""

from pathlib import Path

SORTIE = Path(__file__).resolve().parent.parent / "data" / "images" / "pieces"

ENTETE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img" aria-label="{titre}">
  <defs>
    <linearGradient id="fond" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#111c33"/><stop offset="1" stop-color="#0a1120"/>
    </linearGradient>
    <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#e2e8f0"/><stop offset="1" stop-color="#94a3b8"/>
    </linearGradient>
    <pattern id="grille" width="20" height="20" patternUnits="userSpaceOnUse">
      <path d="M20 0H0V20" fill="none" stroke="#1e2b45" stroke-width="1"/>
    </pattern>
  </defs>
  <rect width="400" height="300" rx="16" fill="url(#fond)"/>
  <rect width="400" height="300" rx="16" fill="url(#grille)" opacity=".7"/>
"""

PIED = """  <text x="200" y="280" text-anchor="middle" fill="#8fa3bf"
        font-family="DejaVu Sans, Arial, sans-serif" font-size="15" letter-spacing="2">{titre}</text>
</svg>
"""

STYLE = 'stroke="#5eead4" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"'
STYLE2 = 'stroke="#38bdf8" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"'
ACCENT = 'fill="#f59e0b" stroke="none"'
DETAIL = 'stroke="#94a3b8" stroke-width="2" fill="none"'


def batterie() -> str:
    return f"""
  <g {STYLE}>
    <rect x="86" y="82" width="228" height="132" rx="14" fill="#16233c"/>
    <rect x="100" y="96" width="44" height="104" rx="5" fill="#1d2c48"/>
    <rect x="152" y="96" width="44" height="104" rx="5" fill="#1d2c48"/>
    <rect x="204" y="96" width="44" height="104" rx="5" fill="#1d2c48"/>
    <rect x="256" y="96" width="44" height="104" rx="5" fill="#1d2c48"/>
    <path d="M314 120h18v56h-18"/>
  </g>
  <g {STYLE2}>
    <path d="M332 126c22 4 26 20 22 34s-14 18-22 16"/>
    <path d="M120 96V78h34v18M220 96V78h34v18"/>
  </g>
  <circle cx="354" cy="148" r="7" {ACCENT}/>
  <g {DETAIL}>
    <path d="M110 120h24M110 140h24M110 160h24M162 120h24M162 140h24M162 160h24"/>
    <path d="M214 120h24M214 140h24M214 160h24M266 120h24M266 140h24M266 160h24"/>
  </g>
  <text x="200" y="240" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="20">36 V · 10S</text>
"""


def chargeur() -> str:
    return f"""
  <g {STYLE}>
    <rect x="96" y="100" width="150" height="96" rx="12" fill="#16233c"/>
    <path d="M246 128h44c14 0 24 10 24 24v10"/>
    <path d="M314 154v26"/>
    <path d="M306 180h16v14h-16z" fill="#1d2c48"/>
    <path d="M310 194v14M318 194v14"/>
  </g>
  <circle cx="126" cy="126" r="6" {ACCENT}/>
  <g {DETAIL}>
    <path d="M112 156h58M112 172h40"/>
    <path d="M196 118v58"/>
  </g>
  <text x="171" y="226" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">42 V · 2 A</text>
"""


def controleur() -> str:
    return f"""
  <g {STYLE}>
    <rect x="74" y="82" width="252" height="132" rx="10" fill="#123047"/>
    <rect x="96" y="104" width="58" height="40" rx="4" fill="#1b3a52"/>
    <rect x="164" y="104" width="58" height="40" rx="4" fill="#1b3a52"/>
    <rect x="232" y="104" width="58" height="40" rx="4" fill="#1b3a52"/>
  </g>
  <g {STYLE2}>
    <circle cx="112" cy="178" r="14"/><circle cx="152" cy="178" r="14"/>
    <path d="M264 156h44M264 172h44M264 188h44"/>
    <path d="M88 140H74M88 160H74M88 180H74"/>
  </g>
  <g {ACCENT}>
    <circle cx="112" cy="178" r="5"/><circle cx="152" cy="178" r="5"/>
  </g>
  <g {DETAIL}>
    <path d="M100 118h50M168 118h50M236 118h50"/>
    <path d="M180 84v-16M220 84v-16"/>
  </g>
"""


def ecran() -> str:
    return f"""
  <g {STYLE}>
    <rect x="96" y="72" width="208" height="140" rx="16" fill="#0d1a2e"/>
    <rect x="112" y="88" width="176" height="108" rx="8" fill="#0b2436"/>
    <circle cx="200" cy="142" r="34"/>
  </g>
  <g {ACCENT}>
    <path d="M186 142h28M200 128v28"/>
  </g>
  <g {STYLE2}>
    <path d="M96 120H74v44h22M304 120h22v44h-22"/>
    <path d="M304 168c14 0 22 8 22 18"/>
  </g>
  <text x="200" y="238" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="22">25 km/h</text>
"""


def moteur() -> str:
    return f"""
  <g {STYLE}>
    <circle cx="200" cy="148" r="86"/>
    <circle cx="200" cy="148" r="58" fill="#16233c"/>
    <circle cx="200" cy="148" r="20" fill="#1d2c48"/>
  </g>
  <g {STYLE2}>
    <path d="M200 90v-14M200 220v-14M142 148h-14M272 148h-14"/>
    <path d="M158 106l-10-10M252 200l-10-10M242 106l10-10M148 200l-10-10"/>
  </g>
  <g {ACCENT}>
    <circle cx="200" cy="148" r="8"/>
  </g>
  <text x="200" y="262" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">350 W · 8,5"</text>
"""


def pneu() -> str:
    return f"""
  <g {STYLE}>
    <circle cx="200" cy="140" r="92"/>
    <circle cx="200" cy="140" r="64" fill="#16233c"/>
    <circle cx="200" cy="140" r="26" fill="#0d1a2e"/>
  </g>
  <g {DETAIL} stroke-dasharray="6 7">
    <circle cx="200" cy="140" r="82"/>
  </g>
  <g {STYLE2}>
    <path d="M200 48v16M200 216v16M108 140h16M276 140h16"/>
  </g>
  <g {ACCENT}>
    <path d="M200 114v52M174 140h52"/>
  </g>
  <text x="200" y="272" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">8,5 x 2 · 10 x 2,5</text>
"""


def frein() -> str:
    return f"""
  <g {STYLE}>
    <circle cx="176" cy="142" r="76"/>
    <circle cx="176" cy="142" r="24" fill="#16233c"/>
    <path d="M252 96h30v92h-30z" fill="#16233c"/>
  </g>
  <g {DETAIL}>
    <circle cx="176" cy="142" r="60" stroke-dasharray="4 8"/>
    <circle cx="176" cy="82" r="5" fill="#94a3b8"/><circle cx="176" cy="202" r="5" fill="#94a3b8"/>
    <circle cx="116" cy="142" r="5" fill="#94a3b8"/><circle cx="236" cy="142" r="5" fill="#94a3b8"/>
  </g>
  <g {ACCENT}>
    <rect x="262" y="118" width="12" height="24" rx="3"/>
    <rect x="262" y="148" width="12" height="24" rx="3"/>
  </g>
  <text x="200" y="258" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">Disque · plaquettes</text>
"""


def accelerateur() -> str:
    return f"""
  <g {STYLE}>
    <path d="M64 160h152"/>
    <rect x="70" y="130" width="118" height="60" rx="28" fill="#16233c"/>
    <path d="M188 160h44"/>
    <circle cx="252" cy="160" r="26" fill="#16233c"/>
  </g>
  <g {STYLE2}>
    <path d="M216 160h72M252 134v-22"/>
    <path d="M300 148l18 12-18 12"/>
  </g>
  <g {ACCENT}>
    <circle cx="252" cy="160" r="9"/>
  </g>
  <text x="200" y="248" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">Hall · 3 fils</text>
"""


def structure() -> str:
    return f"""
  <g {STYLE}>
    <path d="M150 78v126"/>
    <path d="M150 78h78"/>
    <path d="M150 204l-42 44"/>
    <path d="M108 248h-24"/>
    <path d="M228 78v30"/>
    <circle cx="228" cy="120" r="14"/>
  </g>
  <g {STYLE2}>
    <path d="M150 140l34 34"/>
    <path d="M150 116l52 18"/>
    <path d="M108 248l-10 10"/>
  </g>
  <g {ACCENT}>
    <circle cx="228" cy="120" r="5"/>
  </g>
  <text x="200" y="282" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">Potence · béquille</text>
"""


def eclairage() -> str:
    return f"""
  <g {STYLE}>
    <rect x="112" y="112" width="176" height="72" rx="16" fill="#16233c"/>
    <rect x="132" y="128" width="136" height="40" rx="8" fill="#0b2436"/>
    <path d="M112 148H84"/>
  </g>
  <g {ACCENT}>
    <rect x="146" y="138" width="22" height="20" rx="4"/>
    <rect x="176" y="138" width="22" height="20" rx="4"/>
    <rect x="206" y="138" width="22" height="20" rx="4"/>
  </g>
  <g {STYLE2}>
    <path d="M300 124l24-14M304 148h30M300 172l24 14"/>
  </g>
  <text x="200" y="236" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">LED · 5/12 V</text>
"""


def divers() -> str:
    return f"""
  <g {STYLE}>
    <path d="M110 196l72-72 26 26-72 72z" fill="#16233c"/>
    <path d="M176 118l26-26 30 30-26 26z" fill="#1d2c48"/>
    <path d="M214 200l60-60 20 20-60 60z" fill="#16233c"/>
  </g>
  <g {STYLE2}>
    <path d="M88 232h224"/>
    <path d="M236 122l20-20"/>
  </g>
  <g {ACCENT}>
    <circle cx="256" cy="156" r="7"/>
  </g>
  <text x="200" y="268" text-anchor="middle" fill="#5eead4" font-family="DejaVu Sans, Arial" font-size="18">Outillage · consommables</text>
"""


ILLUSTRATIONS = {
    "batterie.svg": ("Batterie", batterie),
    "chargeur.svg": ("Chargeur", chargeur),
    "controleur.svg": ("Contrôleur", controleur),
    "ecran.svg": ("Écran / dashboard", ecran),
    "moteur.svg": ("Moteur / roue", moteur),
    "pneu.svg": ("Pneu", pneu),
    "frein.svg": ("Frein", frein),
    "accelerateur.svg": ("Accélérateur", accelerateur),
    "structure.svg": ("Structure", structure),
    "eclairage.svg": ("Éclairage", eclairage),
    "divers.svg": ("Divers", divers),
}


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, (titre, fabrique) in ILLUSTRATIONS.items():
        contenu = ENTETE.format(titre=titre) + fabrique() + PIED.format(titre=titre)
        (SORTIE / nom).write_text(contenu, encoding="utf-8")
        print(f"écrit : {SORTIE / nom}")


if __name__ == "__main__":
    main()
