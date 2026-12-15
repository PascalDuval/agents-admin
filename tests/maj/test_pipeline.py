"""Mise à jour (J21) : déroulé complet sur de fausses archives, services simulés (sans réseau, base ni Mistral)."""

import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

from agent_admin.evals.dataset import Question
from agent_admin.index.build import BuildError
from agent_admin.maj.__main__ import main
from agent_admin.maj.pipeline import Options, Paths, Services, prune_archives, run

NS = 'xmlns:dc="http://purl.org/dc/elements/1.1/"'


def fiche_xml(identifier: str, date_maj: str = "2026-11-01", texte: str = "Texte de la fiche") -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?><Publication {NS} ID="{identifier}" '
            f'type="Fiche Question-réponse conditionnée" '
            f'spUrl="https://www.service-public.gouv.fr/particuliers/vosdroits/{identifier}">'
            f"<dc:title>Fiche {identifier} – démarche</dc:title><dc:description>Résumé</dc:description>"
            f"<dc:date>modified {date_maj}</dc:date><Theme ID=\"N1\"><Titre>Thème</Titre></Theme>"
            f"<Texte><Paragraphe>{texte}</Paragraphe></Texte></Publication>")


def make_archive(path: Path, fiches: dict[str, tuple[str, str]], redirections: dict[str, str] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for identifier, (date_maj, texte) in fiches.items():
            archive.writestr(f"{identifier}.xml", fiche_xml(identifier, date_maj, texte))
        if redirections:
            items = "".join(f'<Redirection from="{a}" to="{b}"/>' for a, b in redirections.items())
            archive.writestr("redirections.xml", f'<?xml version="1.0"?><Redirections>{items}</Redirections>')
    return path


J0 = {"F1": ("2026-11-01", "Un"), "F2": ("2026-11-01", "Deux"), "F3": ("2026-11-01", "Trois")}
# J1 : F1 modifiée, F3 disparue (redirigée vers F30), F30 nouvelle, F2 datée dans le futur
J1 = {"F1": ("2026-12-07", "Un, modifié"), "F2": ("2027-01-01", "Deux"), "F30": ("2026-12-07", "Trente")}


class Fake:
    """Services simulés : enregistrent les appels."""

    def __init__(self, cost=0.002, top5=95.6, size=431.0, build_error=None, e2e_score=96.0, n_questions=50):
        self.calls: list[str] = []
        self.n_questions = n_questions
        self.cost, self.top5, self.size, self.build_error, self.e2e_score = cost, top5, size, build_error, e2e_score
        self.questions = [Question(id="Q001", question="?", theme="t", type="normal", fiches_attendues=["F1"])]

    def services(self, download_to: Path | None = None) -> Services:
        def download(raw_dir):
            self.calls.append("download")
            return download_to

        def estimate(path):
            self.calls.append("estimate")
            return {"cost": self.cost, "tokens": 1000}

        def build(path):
            self.calls.append("build")
            if self.build_error:
                raise self.build_error
            return {"created": 2, "modified": 1, "deleted": 1, "embedded": 3, "cost": 0.0003}

        def retrieval(directory):
            self.calls.append("retrieval")
            return {"top5": self.top5, "questions": self.n_questions, "cost": 0.005,
                    "rapport": "data/maj/rapports/x_retrieval.md"}

        def e2e(directory):
            self.calls.append("e2e")
            return {"score_e2e": self.e2e_score, "orientation_succes_auto": 5, "orientation_n": 5,
                    "cout_total_dollars": 0.25}

        def sizes():
            self.calls.append("sizes")
            return {"base": self.size, "fiches": 20.0, "chunks": 400.0, "chunks_index": 200.0, "retours": 0.02}

        return Services(download=download, estimate=estimate, build=build, retrieval=retrieval, e2e=e2e,
                        sizes=sizes, today=lambda: date(2026, 12, 8), log=lambda message: None,
                        questions=lambda path: self.questions)


@pytest.fixture
def paths(tmp_path) -> Paths:
    return Paths(raw_dir=tmp_path / "raw", processed_dir=tmp_path / "processed", maj_dir=tmp_path / "maj",
                 questions=tmp_path / "questions.jsonl")


def first_run(paths: Paths, fake: Fake | None = None):
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    return run(paths, Options(zip_path=archive), (fake or Fake()).services()), archive


def test_first_run_updates_the_base_creates_the_reference_and_the_report(paths):
    fake = Fake()
    result, archive = first_run(paths, fake)
    assert result.code == 0 and result.statut == "ok", result.alertes
    assert fake.calls == ["estimate", "build", "retrieval", "sizes"]
    assert (paths.processed_dir / "fiches.jsonl").read_text(encoding="utf-8").count("\n") == 3
    etat = json.loads(paths.etat.read_text(encoding="utf-8"))
    assert etat["archive"]["nom"] == archive.name and etat["dernier_passage"]["statut"] == "ok"
    reference = json.loads(paths.reference.read_text(encoding="utf-8"))
    assert reference["top5"] == 95.6 and reference["questions"] == 50 and result.reference_creee
    report = (paths.maj_dir / "2026-12-08.md").read_text(encoding="utf-8")
    assert "✅ Mise à jour faite : 3 fiche(s) changée(s), score 95,6 % (référence créée)." in report
    assert abs(result.cout_reel - 0.0053) < 1e-9


def test_same_archive_again_means_nothing_new_and_no_paid_call(paths):
    first_run(paths)
    paths.history.unlink()
    (paths.maj_dir / "2026-12-08.md").unlink()
    fake = Fake()
    result = run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip"), fake.services())
    assert result.rien_de_nouveau and result.code == 0 and fake.calls == []
    assert not (paths.maj_dir / "2026-12-08.md").exists()  # le rapport du jour n'est pas écrasé
    assert "rien de nouveau" in paths.history.read_text(encoding="utf-8-sig")


def test_weekly_e2e_runs_even_when_nothing_is_new(paths):
    """Le dimanche, la DILA ne publie pas : l'archive est la même, l'évaluation de bout en bout tourne quand même."""
    first_run(paths)
    fake = Fake(e2e_score=96.0)
    result = run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip", e2e=True),
                 fake.services())
    assert result.rien_de_nouveau and fake.calls == ["e2e", "sizes"] and result.code == 0
    assert "Mise à jour faite" in (paths.maj_dir / "2026-12-08.md").read_text(encoding="utf-8")  # pas écrasé
    report = (paths.maj_dir / "2026-12-08-2.md").read_text(encoding="utf-8")
    assert "Rien de nouveau" in report and "Bout en bout : 96,0 %, hors périmètre 5/5" in report
    low = Fake(e2e_score=87.0)
    assert run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip", e2e=True),
               low.services()).code == 2


def test_downloaded_duplicate_is_removed(paths):
    first_run(paths)
    duplicate = paths.raw_dir / "fiches_particuliers_20261208.zip"
    duplicate.write_bytes((paths.raw_dir / "fiches_particuliers_20261130.zip").read_bytes())
    fake = Fake()
    result = run(paths, Options(), fake.services(download_to=duplicate))
    assert result.rien_de_nouveau and fake.calls == ["download"] and not duplicate.exists()


def test_second_day_lists_changes_redirections_and_future_fiches(paths):
    first_run(paths)
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", J1, {"F3": "F30"})
    fake = Fake()
    result = run(paths, Options(zip_path=archive), fake.services())
    c = result.changes
    assert c.nouvelles == ["F30"] and c.modifiees == ["F1", "F2"] and c.disparues == ["F3"]
    assert c.redirigees == {"F3": "F30"} and c.futures == [("F2", "2027-01-01")]
    assert "Q001 : la fiche attendue F1 a été modifiée." in result.infos and result.code == 0
    assert (paths.processed_dir.with_name("processed.prec") / "fiches.jsonl").exists()  # ancienne version gardée


def test_cost_above_the_cap_stops_before_spending(paths):
    fake = Fake(cost=1.20)
    result, _ = first_run(paths, fake)
    assert result.code == 2 and "plafond" in result.alertes[0] and "--force" in result.alertes[0]
    assert fake.calls == ["estimate"]  # aucun embedding, aucune écriture en base
    assert "archive" not in json.loads(paths.etat.read_text(encoding="utf-8"))
    forced = Fake(cost=1.20)
    archive = paths.raw_dir / "fiches_particuliers_20261130.zip"
    assert run(paths, Options(zip_path=archive, force=True), forced.services()).code == 0
    assert "build" in forced.calls


def test_broken_archive_is_a_technical_error_and_the_base_is_untouched(paths):
    first_run(paths)
    broken = paths.raw_dir / "fiches_particuliers_20261208.zip"
    broken.write_bytes(b"PK\x03\x04 pas une vraie archive")
    fake = Fake()
    result = run(paths, Options(zip_path=broken), fake.services())
    assert result.code == 1 and result.erreur and fake.calls == []
    etat = json.loads(paths.etat.read_text(encoding="utf-8"))
    assert etat["archive"]["nom"] == "fiches_particuliers_20261130.zip"  # la base reste celle de la veille
    assert etat["dernier_passage"]["statut"] == "erreur"


def test_truncated_archive_stops_with_an_alert(paths):
    many = {f"F{i}": ("2026-11-01", "x") for i in range(1, 30)}
    make_archive(paths.raw_dir / "fiches_particuliers_20261201.zip", many)
    assert run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261201.zip"),
               Fake().services()).code == 0
    fake = Fake()
    small = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", {"F1": ("2026-11-01", "x")})
    result = run(paths, Options(zip_path=small), fake.services())
    assert result.code == 2 and "1 fiches au lieu de 29" in result.alertes[0] and fake.calls == []


def test_deletion_guard_of_the_build_is_an_alert(paths):
    result, _ = first_run(paths, Fake(build_error=BuildError("Arrêt : 2000 fiches sur 2900 seraient supprimées")))
    assert result.code == 2 and "seraient supprimées" in result.alertes[0]
    assert not (paths.processed_dir / "fiches.jsonl").exists()


def test_expected_fiche_that_disappears_raises_an_alert(paths):
    first_run(paths)
    fake = Fake()
    fake.questions[0].fiches_attendues = ["F3"]
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", J1, {"F3": "F30"})
    result = run(paths, Options(zip_path=archive), fake.services())
    assert result.code == 2 and "Q001 attend la fiche F3" in result.alertes[0] and "F30" in result.alertes[0]


@pytest.mark.parametrize("top5, code", [(92.6, 2), (94.6, 0)])
def test_retrieval_drop_against_the_reference(paths, top5, code):
    first_run(paths)
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", J1)
    result = run(paths, Options(zip_path=archive), Fake(top5=top5).services())
    assert result.code == code and result.top5_reference == 95.6


@pytest.mark.parametrize("size, code, warnings", [(900.0, 2, 0), (750.0, 0, 1), (431.0, 0, 0)])
def test_size_thresholds(paths, size, code, warnings):
    result, _ = first_run(paths, Fake(size=size))
    assert result.code == code and len(result.avertissements) == warnings


def test_e2e_option(paths):
    fake = Fake(e2e_score=87.0)
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    result = run(paths, Options(zip_path=archive, e2e=True), fake.services())
    assert "e2e" in fake.calls and result.e2e == 87.0 and result.code == 2
    assert result.hors_perimetre == "5/5" and abs(result.cout_reel - 0.2553) < 1e-9


def test_dry_run_changes_nothing_and_pays_nothing(paths):
    fake = Fake()
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    result = run(paths, Options(zip_path=archive, dry_run=True), fake.services())
    assert result.code == 0 and result.statut == "essai" and fake.calls == ["estimate", "sizes"]
    assert not paths.processed_dir.exists() and not paths.etat.exists()
    assert "🔎 Essai" in (paths.maj_dir / "2026-12-08-essai.md").read_text(encoding="utf-8")


def test_prune_keeps_the_three_latest_archives(tmp_path):
    for day in ("20261201", "20261202", "20261203", "20261204", "20261205"):
        (tmp_path / f"fiches_particuliers_{day}.zip").write_bytes(b"x")
    (tmp_path / "fiches_particuliers.download").write_bytes(b"x")
    removed = prune_archives(tmp_path)
    assert removed == ["fiches_particuliers_20261202.zip", "fiches_particuliers_20261201.zip"]
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "fiches_particuliers.download", "fiches_particuliers_20261203.zip", "fiches_particuliers_20261204.zip",
        "fiches_particuliers_20261205.zip"]


def test_connection_string_never_appears_in_the_error(paths):
    result, _ = first_run(paths, Fake(build_error=RuntimeError("postgresql://u:secret@hote/base injoignable")))
    assert result.code == 1 and result.erreur == "RuntimeError"
    assert "secret" not in (paths.maj_dir / "2026-12-08.md").read_text(encoding="utf-8")


def test_command_line_prints_the_headline_with_accents(paths, capsys):
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    code = main(["--zip", str(archive)], services=Fake().services(), paths=paths)
    out = capsys.readouterr().out
    assert code == 0 and "✅ Mise à jour faite" in out and "Coût réel : 0.0053 $" in out
    assert main(["--zip", str(paths.raw_dir / "absente.zip")], services=Fake().services(), paths=paths) == 1


def test_reference_is_refused_when_the_number_of_questions_changes(paths):
    """J22 : 125 questions ne se comparent pas à une référence mesurée sur 50 (pas de fausse baisse)."""
    first_run(paths)
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", J1)
    result = run(paths, Options(zip_path=archive), Fake(top5=80.0, n_questions=125).services())
    assert result.code == 2 and result.top5_reference is None
    assert len(result.alertes) == 1 and "Jeu de test modifié : recréez la référence" in result.alertes[0]
    assert "125 questions aujourd'hui, 50 questions" in result.alertes[0] and "--nouvelle-reference" in result.alertes[0]
    assert json.loads(paths.reference.read_text(encoding="utf-8"))["questions"] == 50  # jamais écrasée seule


def test_old_reference_without_number_of_questions_is_refused(paths):
    paths.reference.parent.mkdir(parents=True)
    paths.reference.write_text('{"top5": 95.6, "date": "2026-12-08"}', encoding="utf-8")
    result, _ = first_run(paths)
    assert result.code == 2 and "nombre de questions inconnu" in result.alertes[0]


def test_new_reference_then_daily_runs_without_false_alert(paths, capsys):
    first_run(paths)  # référence sur 50 questions
    fake = Fake(top5=88.0, n_questions=125)
    assert main(["--nouvelle-reference"], services=fake.services(), paths=paths) == 0
    out = capsys.readouterr().out
    assert "Ancienne référence : 95.6 % en top 5 sur 50 questions" in out
    assert "Nouvelle référence : 88.0 % en top 5 sur 125 questions" in out
    assert fake.calls == ["retrieval"]  # ni téléchargement, ni base
    reference = json.loads(paths.reference.read_text(encoding="utf-8"))
    assert reference == {"top5": 88.0, "questions": 125, "date": "2026-12-08",
                         "archive": "fiches_particuliers_20261130.zip"}
    assert json.loads((paths.maj_dir / "reference.prec.json").read_text(encoding="utf-8"))["questions"] == 50
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261208.zip", J1)
    assert run(paths, Options(zip_path=archive, sans_eval=True), fake.services()).code == 0
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261209.zip", J0)
    result = run(paths, Options(zip_path=archive), Fake(top5=87.5, n_questions=125).services())
    assert result.code == 0 and result.top5_reference == 88.0 and result.alertes == []


def test_old_feedback_is_purged_every_day_even_when_nothing_is_new(paths):
    """J24 : les retours de plus de 12 mois sont supprimés à chaque passage (pas en essai)."""
    first_run(paths)
    days = []
    fake = Fake()
    services = fake.services()
    services.purge_retours = lambda day: days.append(day) or 2
    result = run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip"), services)
    assert result.rien_de_nouveau and days == [date(2026, 12, 8)]
    assert "Retours de plus de 12 mois supprimés : 2." in result.infos

    services.purge_retours = lambda day: days.append(day) or 0
    run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip", dry_run=True), services)
    assert len(days) == 1  # pas de purge en essai


def test_purge_failure_only_warns(paths):
    first_run(paths)
    services = Fake().services()

    def broken(day):
        raise RuntimeError("connexion impossible")
    services.purge_retours = broken
    result = run(paths, Options(zip_path=paths.raw_dir / "fiches_particuliers_20261130.zip"), services)
    assert result.erreur is None and result.code == 0
    assert any("Purge des retours" in w for w in result.avertissements)


# --- J25 : état de la mise à jour dans Neon (table maj_etat, lue par l'appli en ligne) ---------------------------

def test_state_is_written_to_neon_after_each_run_but_not_in_dry_run(paths):
    saved = []
    services = Fake().services()
    services.save_etat = lambda passage, statut, date_archive: saved.append((statut, date_archive))
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    run(paths, Options(zip_path=archive), services)
    assert saved == [("ok", "2026-11-30")]
    run(paths, Options(zip_path=archive), services)  # rien de nouveau : date de l'archive reprise de etat.json
    assert saved[-1] == ("rien de nouveau", "2026-11-30")
    run(paths, Options(zip_path=archive, dry_run=True), services)
    assert len(saved) == 2


def test_neon_state_failure_only_warns_and_keeps_the_local_file(paths):
    services = Fake().services()

    def broken(passage, statut, date_archive):
        raise RuntimeError("postgresql://user:secret@host/db injoignable")
    services.save_etat = broken
    archive = make_archive(paths.raw_dir / "fiches_particuliers_20261130.zip", J0)
    result = run(paths, Options(zip_path=archive), services)
    assert result.code == 0 and any("non écrit dans Neon" in w for w in result.avertissements)
    assert not any("secret" in w for w in result.avertissements)
    assert json.loads(paths.etat.read_text(encoding="utf-8"))["dernier_passage"]["statut"] == "ok"
