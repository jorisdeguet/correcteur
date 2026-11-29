"""Dossier ``~/.correction`` du prof : configuration personnelle et données partagées par session.

::

    ~/.correction/
        config.toml          calendrier des remises, préférences (jamais effacé)
        logins.json          logins GitHub (git_classroom ; jamais effacé)
        A26/                 une session (A = automne, H = hiver, E = été)
            dossiers.txt     dossiers de copies corrigés pendant la session (pour corr nettoyer)
            <cache>/         données partagées par les corrections (venv étudiant, CSV, autocorrecteurs…)

``corr nettoyer`` libère l'espace d'une session terminée : le dossier de session et, dans chaque
dossier de copies enregistré, les copies de travail extraites et les environnements Python.
Le cache des résultats (``etat.sqlite``), ``config.toml`` et les PDF sont conservés.

La variable d'environnement ``CORRECTEUR_DOSSIER`` remplace ``~/.correction`` (tests, autre disque).
"""

from __future__ import annotations

import os
import re
import threading
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

MODELE_CONFIG = """\
# Configuration personnelle de correction (toutes les sessions, tous les cours).

# Calendrier des remises : fiche YAML du site du département (URL ou chemin local).
# Une recette déclarée avec remise="Remise TP2 partie 1" y prend l'échéance de chaque groupe.
# calendrier = "https://raw.githubusercontent.com/departement-info-cem/departement-info-cem.github.io/refs/heads/main/data/profs/prenom.nom.yaml"

# Copie locale du calendrier, utilisée si le site est inaccessible.
# calendrier_local = "~/Documents/GitHub/departement-info-cem.github.io/data/profs/prenom.nom.yaml"
"""

_SESSION_RE = re.compile(r"^[HAE]\d{2}$")
_verrou = threading.Lock()


def racine() -> Path:
    return Path(os.environ.get("CORRECTEUR_DOSSIER") or Path.home() / ".correction").expanduser()


def session_courante(jour: date | None = None) -> str:
    """H (janvier à mai), E (juin, juillet), A (août à décembre), puis l'année : « A26 »."""
    jour = jour or date.today()
    code = "H" if jour.month <= 5 else "E" if jour.month <= 7 else "A"
    return f"{code}{jour.year % 100:02d}"


def dossier(session: str | None = None, *sous: str) -> Path:
    """``~/.correction/<session>/<sous…>``, créé au besoin (session courante par défaut)."""
    chemin = racine().joinpath(session or session_courante(), *sous)
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin


def sessions() -> list[str]:
    """Sessions présentes dans ``~/.correction``."""
    r = racine()
    return sorted(p.name for p in r.iterdir() if p.is_dir() and _SESSION_RE.match(p.name)) if r.is_dir() else []


def config() -> dict[str, Any]:
    """``~/.correction/config.toml`` (créé à partir du modèle s'il est absent)."""
    chemin = racine() / "config.toml"
    if not chemin.is_file():
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(MODELE_CONFIG, encoding="utf-8")
        except OSError:
            return {}
    with chemin.open("rb") as f:
        return tomllib.load(f)


def enregistrer_dossier(chemin: Path, session: str | None = None) -> None:
    """Note qu'un dossier de copies a servi pendant la session (pour ``corr nettoyer``)."""
    chemin = Path(chemin).resolve()
    with _verrou:
        try:
            registre = dossier(session) / "dossiers.txt"
            connus = set(registre.read_text(encoding="utf-8").splitlines()) if registre.is_file() else set()
            if str(chemin) not in connus:
                with registre.open("a", encoding="utf-8") as f:
                    f.write(f"{chemin}\n")
        except OSError:
            pass  # le registre ne doit jamais bloquer une correction


def dossiers_enregistres(session: str) -> list[Path]:
    registre = racine() / session / "dossiers.txt"
    if not registre.is_file():
        return []
    return [Path(l) for l in dict.fromkeys(registre.read_text(encoding="utf-8").splitlines()) if l.strip()]
