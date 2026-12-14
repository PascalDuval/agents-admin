"""Mise à jour (J21) : comparaison des fiches, contrôles d'archive, effets sur le jeu de test, seuils, rapport."""

import zipfile
from datetime import date

import pytest

from agent_admin.evals.dataset import Question
from agent_admin.maj import changes, quality
from agent_admin.maj.report import (MajResult, append_history, headline, maj_status, render_markdown, save_json)


def fiche(identifier, date_maj="2026-11-01", texte="Texte", archive="a.zip"):
    return {"id": identifier, "date_maj": date_maj, "corps": [{"texte": texte}],
            "source": {"archive": archive, "date_archive": "2026-11-30"}}


# --- Différences ----------------------------------------------------------------------------

def test_compare_detects_new_modified_and_disappeared_fiches_ignoring_the_source():
    before = [fiche("F1"), fiche("F2"), fiche("F3"), fiche("F10")]
    after = [fiche("F1", archive="b.zip"), fiche("F2", date_maj="2026-12-01"), fiche("F10", texte="Nouveau"),
             fiche("F4")]
    result = changes.compare_fiches(before, after)
    assert result.nouvelles == ["F4"] and result.modifiees == ["F2", "F10"] and result.disparues == ["F3"]
    assert result.total == 4


def test_redirections_are_read_from_the_archive(tmp_path):
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("redirections.xml", '<?xml version="1.0"?><Redirections><Redirection from="F3" to="F30" '
                         'date="2026-12-01"/><Redirection from="F5" to="N7"/></Redirections>')
    assert changes.read_redirections(path) == {"F3": "F30", "F5": "N7"}
    empty = tmp_path / "b.zip"
    with zipfile.ZipFile(empty, "w") as archive:
        archive.writestr("menu.xml", "<Menu/>")
    assert changes.read_redirections(empty) == {}


def test_build_changes_lists_redirected_and_future_fiches():
    result = changes.build_changes([fiche("F1"), fiche("F3")], [fiche("F1", date_maj="2027-01-01")],
                                   {"F3": "F30", "F9": "F90"}, date(2026, 12, 8))
    assert result.redirigees == {"F3": "F30"}  # seulement les fiches disparues
    assert result.futures == [("F1", "2027-01-01")]
    assert changes.future_fiches([fiche("F1", date_maj="2027-01-01")], None) == []


@pytest.mark.parametrize("report, previous, expected", [
    ({"fichiers_lus": 1000, "nb_erreurs": 0, "fiches_ecrites": 2900}, 2910, 0),
    ({"fichiers_lus": 1000, "nb_erreurs": 10, "fiches_ecrites": 2900}, 2910, 1),  # 1 % illisible
    ({"fichiers_lus": 1000, "nb_erreurs": 0, "fiches_ecrites": 2500}, 2910, 1),  # -14 %
    ({"fichiers_lus": 1000, "nb_erreurs": 0, "fiches_ecrites": 3300}, 2910, 1),  # +13 %
    ({"fichiers_lus": 0, "nb_erreurs": 0, "fiches_ecrites": 0}, 2910, 1),  # archive vide
    ({"fichiers_lus": 10, "nb_erreurs": 0, "fiches_ecrites": 3}, 0, 0),  # premier passage
])
def test_ingestion_problems(report, previous, expected):
    assert len(changes.ingestion_problems(report, previous)) == expected


def question(identifier, attendues, acceptables=()):
    return Question(id=identifier, question="?", theme="t", type="normal", fiches_attendues=list(attendues),
                    fiches_acceptables=list(acceptables))


def test_dataset_findings_alert_on_a_missing_expected_fiche_and_inform_otherwise():
    found = changes.Changes(modifiees=["F2"], disparues=["F3", "F4"])
    alerts, infos = changes.dataset_findings(
        [question("Q001", ["F3"]), question("Q002", ["F2"]), question("Q003", ["F1"], ["F4"])],
        {"F1", "F2"}, found, {"F3": "F30"})
    assert len(alerts) == 1 and "Q001" in alerts[0] and "redirigée vers F30" in alerts[0]
    assert "à la main" in alerts[0]
    assert infos == ["Q002 : la fiche attendue F2 a été modifiée.", "Q003 : la fiche acceptable F4 n'existe plus."]


# --- Seuils ---------------------------------------------------------------------------------

def test_retrieval_alert_after_a_drop_of_more_than_2_points():
    assert quality.retrieval_alert(92.6, 95.6) is not None  # 3 points
    assert quality.retrieval_alert(94.6, 95.6) is None  # 1 point
    assert quality.retrieval_alert(97.0, 95.6) is None
    assert quality.retrieval_alert(50.0, None) is None  # pas encore de référence


def test_e2e_alerts():
    assert quality.e2e_alerts({"score_e2e": 96.0, "orientation_succes_auto": 5, "orientation_n": 5}) == []
    assert len(quality.e2e_alerts({"score_e2e": 87.5, "orientation_succes_auto": 4, "orientation_n": 5})) == 2
    # J23 : seuil 88 % sur 122 questions (90,2 % mesuré : pas d'alerte)
    assert quality.E2E_MIN == 88.0
    assert quality.e2e_alerts({"score_e2e": 90.2, "orientation_succes_auto": 13, "orientation_n": 13}) == []


@pytest.mark.parametrize("size, level", [(430, "ok"), (700, "avertissement"), (849.9, "avertissement"),
                                         (850, "alerte"), (1000, "alerte")])
def test_size_levels(size, level):
    assert quality.size_level(size)[0] == level


# --- Rapport, historique, état --------------------------------------------------------------

def test_headlines_and_codes():
    ok = MajResult(jour=date(2026, 12, 8), changes=changes.Changes(modifiees=["F1"] * 12), top5=95.6)
    assert headline(ok) == "✅ Mise à jour faite : 12 fiche(s) changée(s), score 95,6 % (stable)." and ok.code == 0
    alert = MajResult(jour=date(2026, 12, 8), alertes=["Q001 attend…", "autre"])
    assert headline(alert).startswith("⚠️ À regarder : Q001") and "+ 1 autre" in headline(alert)
    assert alert.code == 2
    error = MajResult(jour=date(2026, 12, 8), erreur="URLError")
    assert error.code == 1 and headline(error).startswith("❌")
    nothing = MajResult(jour=date(2026, 12, 8), rien_de_nouveau=True)
    assert nothing.code == 0 and "Rien de nouveau" in headline(nothing)
    assert MajResult(jour=date(2026, 12, 8), dry_run=True).statut == "essai"


def test_markdown_report_is_in_french_with_accents():
    result = MajResult(jour=date(2026, 12, 8), archive="fiches_particuliers_20261208.zip", date_archive="2026-12-08",
                       fiches=2912, fiches_veille=2910,
                       changes=changes.Changes(nouvelles=["F9"], modifiees=["F2"], disparues=["F3"],
                                               redirigees={"F3": "F30"}, futures=[("F1", "2027-01-01")]),
                       cout_estime=0.0021, cout_reel=0.0071, top5=95.6, top5_reference=95.6,
                       tailles={"base": 431.2, "fiches": 20.0, "chunks": 400.0, "retours": 0.02},
                       infos=["Q002 : la fiche attendue F2 a été modifiée."])
    text = render_markdown(result)
    assert text.startswith("# Mise à jour des fiches – 08/12/2026\n\n✅ Mise à jour faite")
    for expected in ("Service-Public.gouv.fr / DILA", "Nouvelles (1) : F9", "F3 → F30", "F1 (01/01/2027)", "(du 08/12/2026)",
                     "0,0071 $", "95,6 %", "Base : 431,2 Mo", "Pour information"):
        assert expected in text, expected


def test_history_csv_has_a_header_then_one_line_per_run(tmp_path):
    path = tmp_path / "historique.csv"
    append_history(path, MajResult(jour=date(2026, 12, 8), top5=95.6, tailles={"base": 431.0}))
    append_history(path, MajResult(jour=date(2026, 12, 9), rien_de_nouveau=True))
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0].startswith("date;statut;archive") and len(lines) == 3
    assert lines[1].startswith("2026-12-08;ok;") and ";95.6;" in lines[1]
    assert lines[2].startswith("2026-12-09;rien de nouveau;")


def test_update_status_for_the_health_route(tmp_path):
    path = tmp_path / "etat.json"
    assert maj_status(path, date(2026, 12, 8)) == "inconnu"
    save_json(path, {"dernier_passage": {"date": "2026-12-08T07:00:00", "statut": "ok"}})
    assert maj_status(path, date(2026, 12, 8)) == "ok"
    assert maj_status(path, date(2026, 12, 12)) == "alerte"  # aucun passage depuis 4 jours
    save_json(path, {"dernier_passage": {"date": "2026-12-08T07:00:00", "statut": "alerte"}})
    assert maj_status(path, date(2026, 12, 8)) == "alerte"
