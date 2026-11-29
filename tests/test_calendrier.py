"""Échéances par groupe (calendrier YAML, config.toml), ~/.correction et corr nettoyer."""

import csv

from correcteur import calendrier, cli, echeance, utilisateur
from correcteur.etat import Etat
from test_recette import BOGUE, SOLUTION, recette_test

YAML = """\
calendrier:
  - { date: 2026-11-30, titre: "Remise TP2 partie 1 (10 %)", cours: 420-SN1-RE, groupe: 1050, type: remise, debut: "23:59" }
  - { date: 2026-11-26, titre: "Remise TP2 partie 1 (10 %)", cours: 420-SN1-RE, groupe: 1060, type: remise, debut: "12:00" }
  - { date: 2026-12-22, titre: "Remise finale TP2 (15 %)", cours: 420-SN1-RE, groupe: 1050, type: remise }
  - { date: 2026-09-21, titre: "Remise TP2 · Interface graphique", cours: 420-5N6-EM, groupe: 1020, type: remise }
  - { date: 2026-11-27, titre: "Examen final formatif", cours: 420-SN1-RE, groupe: 1060, type: examen }
#  - { date: 2026-11-01, titre: "Remise TP2 partie 1", cours: 420-SN1-RE, groupe: 1070, type: remise }
"""


def test_echeances_du_calendrier():
    assert calendrier.echeances("Remise TP2 partie 1", texte=YAML) == {
        "1050": "2026-11-30T23:59", "1060": "2026-11-26T12:00"}
    assert calendrier.echeances("Remise TP2", cours="SN1", texte=YAML) == {
        "1050": "2026-11-30T23:59", "1060": "2026-11-26T12:00"}  # 5N6 exclu ; finale ≠ « Remise TP2… »
    assert calendrier.echeances("Remise finale TP2", texte=YAML) == {"1050": "2026-12-22T23:59"}
    assert set(calendrier.remises("420-SN1-RE", texte=YAML)) == {"Remise TP2 partie 1 (10 %)", "Remise finale TP2 (15 %)"}


def test_echeance_par_groupe_et_prolongation():
    e = echeance.Echeances.depuis("2026-11-04T23:59-05:00", {"1234567": "+1j"},
                                  {"1060": "2026-11-10T23:59-05:00"})
    assert e.pour("7654321", "1050") == e.echeance  # groupe sans échéance propre
    assert e.pour("7654321", "1060") == echeance.lire_date("2026-11-10T23:59-05:00")
    assert e.pour("1234567", "1060") == echeance.lire_date("2026-11-11T23:59-05:00")  # +1j depuis le groupe
    assert echeance.Echeances.depuis(None, None, {"1060": "2026-11-10"}).definie


def test_recette_echeances_par_groupe(tmp_path, depot, classe_csv, dossier_utilisateur):
    # Gagnon (1050) corrige après le 26 : en retard pour 1060, à temps pour 1050 (le 30).
    depot("TP-7654321-GAGNON", [("2026-11-20T20:00:00-05:00", {"solution.py": BOGUE}),
                                ("2026-11-28T08:00:00-05:00", {"solution.py": SOLUTION})])
    (tmp_path / "cal.yaml").write_text(YAML.replace("1060", "XXXX").replace("1050", "1050"), encoding="utf-8")
    (dossier_utilisateur / "config.toml").write_text(f'calendrier = "{(tmp_path / "cal.yaml").as_posix()}"\n')
    argv = [str(tmp_path), "1050", "--classe", str(classe_csv), "--sans-diagnostic"]

    r = recette_test([])
    r.remise = "Remise TP2 partie 1"
    r.main(argv)
    with (tmp_path / "corrections-TEST" / "groupe-1050-notes.csv").open(encoding="utf-8-sig") as f:
        assert {l["Matricule"]: l["Total"] for l in csv.DictReader(f, delimiter=";")}["7654321"] == "1"

    # [echeances_groupes] de config.toml l'emporte sur le calendrier : le 26, le commit du 28 est en retard.
    Etat(tmp_path).modifier_config(echeances_groupes={"1050": "2026-11-26T23:59-05:00"})
    r = recette_test([])
    r.remise = "Remise TP2 partie 1"
    r.main(argv)
    with (tmp_path / "corrections-TEST" / "groupe-1050-notes.csv").open(encoding="utf-8-sig") as f:
        assert {l["Matricule"]: l["Total"] for l in csv.DictReader(f, delimiter=";")}["7654321"] == "0"

    # Le dossier de copies est enregistré pour la session courante.
    assert tmp_path.resolve() in utilisateur.dossiers_enregistres(utilisateur.session_courante())


def test_nettoyer(tmp_path, dossier_utilisateur):
    vieux, courant = tmp_path / "vieux", tmp_path / "courant"
    for d in (vieux, courant):
        (d / ".correction" / "copies" / "123").mkdir(parents=True)
        (d / ".correction" / "copies" / "123" / "a.py").write_text("x" * 1000)
        (d / ".correction" / "etat.sqlite").write_text("cache")
    utilisateur.enregistrer_dossier(vieux, "H26")
    utilisateur.enregistrer_dossier(courant, "H26")
    utilisateur.enregistrer_dossier(courant)  # aussi utilisé cette session : conservé
    (utilisateur.dossier("H26", "python-etudiant") / "f").write_text("venv")

    assert cli.main(["nettoyer"]) == 0  # aperçu : rien n'est effacé
    assert (vieux / ".correction" / "copies").exists()

    assert cli.main(["nettoyer", "--supprimer"]) == 0
    assert not (vieux / ".correction" / "copies").exists()
    assert (vieux / ".correction" / "etat.sqlite").exists()
    assert (courant / ".correction" / "copies").exists()
    assert not (dossier_utilisateur / "H26").exists()
    assert utilisateur.sessions() == [utilisateur.session_courante()]
