"""Échéances par groupe tirées du calendrier du prof (fiche YAML du site du département).

Format attendu (une entrée par ligne, style « flow » YAML) ::

    calendrier:
      - { date: 2026-11-26, titre: "Remise TP2 partie 1 (10 %)", cours: 420-SN1-RE, groupe: 1070, type: remise, debut: "23:59" }

Seules les entrées ``type: remise`` (ou sans type) dont le titre commence par le titre cherché sont
retenues ; l'heure est ``debut`` si présente, sinon 23:59. Pas de dépendance YAML : chaque ligne
``- { … }`` est lue avec une expression régulière.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.request import urlopen

from . import console, utilisateur

_CHAMP_RE = re.compile(r'(\w+):\s*(?:"([^"]*)"|\'([^\']*)\'|([^,}]*))')


def entrees(texte: str) -> list[dict[str, str]]:
    """Entrées ``- { clé: valeur, … }`` non commentées du YAML."""
    resultat = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if ligne.startswith("- {"):
            resultat.append({k: (a or b or c).strip() for k, a, b, c in _CHAMP_RE.findall(ligne[3:].rstrip("}"))})
    return resultat


def lire(source: str | None = None, secours: str | None = None) -> str:
    """Texte du calendrier : ``source`` (URL ou chemin), sinon ``calendrier`` de ~/.correction/config.toml ;
    la copie locale ``secours`` (ou ``calendrier_local``) sert si la source est inaccessible."""
    reglages = utilisateur.config()
    source = source or reglages.get("calendrier")
    secours = secours or reglages.get("calendrier_local")
    if not source:
        return ""
    try:
        if source.startswith(("http://", "https://")):
            with urlopen(source, timeout=15) as r:
                return r.read().decode("utf-8")
        return Path(source).expanduser().read_text(encoding="utf-8")
    except Exception as erreur:
        if secours and Path(secours).expanduser().is_file():
            console.attention(f"Calendrier inaccessible ({erreur}) : copie locale {secours}.")
            return Path(secours).expanduser().read_text(encoding="utf-8")
        console.attention(f"Calendrier inaccessible ({erreur}).")
        return ""


def echeances(titre: str, cours: str | None = None, texte: str | None = None) -> dict[str, str]:
    """{groupe: "AAAA-MM-JJTHH:MM"} des remises dont le titre commence par ``titre``.

    ``cours`` : code complet (« 420-SN1-RE ») ou partiel (« SN1 ») ; None = tous les cours."""
    resultat = {}
    for e in entrees(lire() if texte is None else texte):
        if e.get("type", "remise") != "remise" or not e.get("titre", "").startswith(titre):
            continue
        if cours and cours not in e.get("cours", "").split("-") and cours != e.get("cours"):
            continue
        if e.get("groupe") and e.get("date"):
            resultat[e["groupe"]] = f"{e['date']}T{e.get('debut') or '23:59'}"
    return resultat


def remises(cours: str | None = None, texte: str | None = None) -> dict[str, dict[str, str]]:
    """{titre: {groupe: date}} de toutes les remises (d'un cours), pour proposer un choix."""
    resultat: dict[str, dict[str, str]] = {}
    for e in entrees(lire() if texte is None else texte):
        if e.get("type") != "remise" or not e.get("groupe") or not e.get("date"):
            continue
        if cours and cours not in e.get("cours", "").split("-") and cours != e.get("cours"):
            continue
        resultat.setdefault(e.get("titre", ""), {})[e["groupe"]] = f"{e['date']}T{e.get('debut') or '23:59'}"
    return resultat
