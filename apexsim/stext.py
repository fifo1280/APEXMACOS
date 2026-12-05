"""Služební texty: kód cílové zastávky nebo zvláštního textu (čertovská jízda, autoškola…) + linka → text na panelu a APEXu."""

# zvláštní texty (kódy 901+ se nepletou s kódy zastávek, ty jsou ve stops.txt jako stop_code)
SPECIAL = {
    "901": "Čertovská jízda",
    "902": "Mikulášská jízda",
    "903": "Manipulační jízda",
    "904": "Služební jízda",
    "905": "Autoškola",
    "906": "DPMLJ",
    "907": "Vánoční jízda",
    "908": "Zvláštní jízda",
    "909": "Mimo provoz",
    "910": "Nenastupovat",
    "911": "Jízda do vozovny",
    "912": "Zkušební jízda",
    "913": "Vůz jede do garáží",
    "914": "Vůz jede do vozovny",
    "915": "Vůz jede do dílen",
    "916": "Vůz jede na odstavnou kolej",
    "917": "Vůz jede do myčky",
    "918": "Vůz jede na konečnou",
    "919": "Technická závada",
    "920": "Porucha vozu",
    "921": "Nehoda",
    "922": "Objízdná trasa",
    "923": "Výluka",
    "924": "Náhradní doprava",
    "925": "Posilový spoj",
    "926": "Přistavení vozu",
    "927": "Odtah vozu",
    "928": "Čištění vozu",
    "929": "Přestávka",
    "930": "Výměna řidiče",
    "931": "Návrat do vozovny",
    "932": "Jízda na pracoviště",
    "933": "Smluvní doprava",
    "934": "Objednaná jízda",
    "935": "Soukromá akce",
    "936": "Svatební jízda",
    "937": "Filmování",
    "938": "Výcviková jízda",
    "939": "Kontrolní jízda",
    "940": "Technická prohlídka",
    "941": "Diagnostika vozu",
    "942": "Zkouška brzd",
    "943": "Přejezd na vozovnu",
    "944": "Přejezd z vozovny",
    "945": "Seřizovací jízda",
}


def stop_codes(g):
    """kód zastávky (stop_code z GTFS) → název"""
    out = {}
    for s in g.stops.values():
        c = (s.get("stop_code") or "").strip()
        if c.isdigit() and c not in out:                      # jen číselné kódy (stanoviště typu „3 / 1“ se nedají zadat)
            out[c] = s.get("stop_name", "")
    return out


def resolve(g, code):
    code = str(code).strip().lstrip("0") or ("0" if str(code).strip() else "")
    if not code:
        return None
    if code in SPECIAL:
        return SPECIAL[code]
    return stop_codes(g).get(code)
