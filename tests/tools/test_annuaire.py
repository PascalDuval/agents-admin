"""Tests de l'outil Annuaire (J14) : API simulées à partir des réponses enregistrées dans tests/fixtures/annuaire/."""

import json
import re
from pathlib import Path

import pytest

from agent_admin.tools import annuaire
from agent_admin.tools.annuaire import (ANNUAIRE_URL, COMPETENCE_DATASET, GEO_URL, SERVICES_DATASET, AnnuaireError,
                                        CachedFetch, Commune, format_plage, guichets_competents, heure,
                                        parse_guichet, pivot_libre, sort_guichets, trouver_communes)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "annuaire"
NANTUA_CENTRE = (5.6079, 46.1486)


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


SERVICES = [r for f in FIXTURES.glob("service_*.json") for r in load(f.name)["results"]]


class FakeApi:
    """Répond comme les trois API à partir des fixtures ; note les appels."""

    def __init__(self, fail: bool = False):
        self.calls: list[tuple[str, dict]] = []
        self.fail = fail

    def __call__(self, url, params):
        self.calls.append((url, dict(params)))
        if self.fail:
            raise AnnuaireError("API indisponible (simulée)")
        if url == GEO_URL:
            if params.get("codePostal") == "69003":
                return load("geo_cp_69003_arrondissement.json" if params.get("type") else "geo_cp_69003.json")
            if params.get("codePostal") == "01130":
                return load("geo_cp_01130.json")
            return {"Nantua": load("geo_nom_nantua.json"), "Saint-Martin": load("geo_nom_ambigu.json")}.get(
                params.get("nom"), [])
        if url.startswith(GEO_URL + "/"):
            return {"centre": {"type": "Point", "coordinates": list(NANTUA_CENTRE)}} if url.endswith("01269") else {}
        if url.endswith(f"{COMPETENCE_DATASET}/records"):
            code, pivot = re.findall(r'"([^"]+)"', params["where"])
            path = FIXTURES / f"comp_{code}.json"
            rows = load(path.name)["results"] if path.exists() else []
            rows = [r for r in rows if r["code_type_service_local"] == pivot]
            return {"total_count": len(rows), "results": rows}
        if url.endswith(f"{SERVICES_DATASET}/records"):
            ids = set(re.findall(r'"([^"]+)"', params["where"]))
            rows = [r for r in SERVICES if r["id"] in ids]
            return {"total_count": len(rows), "results": rows}
        raise AssertionError(f"URL inattendue : {url}")


# --- Communes ---------------------------------------------------------------------------

def test_single_commune_by_name():
    assert trouver_communes("Nantua", fetch=FakeApi()) == [Commune("01269", "Nantua", "01", ("01130", "01460"))]


def test_postal_code_with_several_communes():
    communes = trouver_communes("01130", fetch=FakeApi())
    assert len(communes) == 9 and "Nantua (01)" in [c.libelle for c in communes]


def test_ambiguous_name_keeps_exact_names_in_several_departments():
    communes = trouver_communes("Saint-Martin", fetch=FakeApi())
    assert {c.nom for c in communes} == {"Saint-Martin"} and len({c.departement for c in communes}) == 4


def test_postal_code_of_a_city_with_districts_gives_the_district():
    communes = trouver_communes("69003", fetch=FakeApi())
    assert [(c.code, c.nom) for c in communes] == [("69383", "Lyon 3e Arrondissement")]


def test_unknown_commune_gives_empty_list():
    assert trouver_communes("Zorglubville", fetch=FakeApi()) == []
    assert trouver_communes("   ", fetch=FakeApi()) == []


# --- Guichets ---------------------------------------------------------------------------

def test_nantua_town_hall_with_address_phone_and_hours():
    [mairie] = guichets_competents("01269", "mairie", fetch=FakeApi(), commune_nom="Nantua")
    assert mairie.nom == "Mairie - Nantua"
    assert mairie.adresse == ["17 rue de l'Hôtel-de-Ville", "01130 Nantua"]
    assert mairie.telephones == ["04 74 75 20 55"]
    assert mairie.horaires == ["Du lundi au mercredi : 8 h 30 – 12 h, 13 h 30 – 17 h", "Jeudi : 8 h 30 – 12 h",
                               "Vendredi : 8 h 30 – 12 h, 13 h 30 – 17 h"]
    assert mairie.site == "https://www.nantua.fr/"
    assert mairie.url_annuaire.endswith("7c7f6ca1-3bad-4a18-bc08-fda6cb2fa08d")
    assert mairie.date_maj == "06/03/2025"


def test_several_competent_counters_sorted_town_first_then_distance():
    guichets = guichets_competents("01269", "france_services", fetch=FakeApi(), commune_nom="Nantua")
    assert len(guichets) == 5 and guichets[0].nom == "France services - Nantua"
    assert guichets[1].nom == "France services - Izernore"  # 8,9 km, plus proche qu'Oyonnax (12,8 km)


def test_postal_address_is_not_used_when_a_reception_address_exists():
    guichets = guichets_competents("29019", "cpam", fetch=FakeApi(), commune_nom="Brest")
    assert all(g.adresse[-1] != "29282 Brest Cedex" for g in guichets)
    landerneau = next(g for g in guichets if "Landerneau" in g.nom)
    assert landerneau.commentaire_horaires == "Uniquement sur rendez-vous."
    assert guichets[-1] is landerneau  # hors de Brest : en dernier


def test_unknown_pivot_or_no_competent_counter_gives_empty_list():
    assert guichets_competents("01269", "pivot_inconnu", fetch=FakeApi()) == []
    assert guichets_competents("99999", "mairie", fetch=FakeApi()) == []
    assert guichets_competents("01269", "mairie; drop", fetch=FakeApi()) == []  # pivot mal formé : aucun appel


def test_api_error_is_raised():
    with pytest.raises(AnnuaireError):
        guichets_competents("01269", "mairie", fetch=FakeApi(fail=True))


def test_competence_query_filters_on_commune_and_pivot():
    api = FakeApi()
    guichets_competents("69383", "caf", fetch=api, centre=(4.85, 45.76))
    where = api.calls[0][1]["where"]
    assert where == 'code_insee_commune="69383" and code_type_service_local="caf"'


# --- Cache ------------------------------------------------------------------------------

def test_cache_second_call_without_network_then_expiry(tmp_path):
    api, now = FakeApi(), [1000.0]
    cached = CachedFetch(api, directory=tmp_path, ttl=7 * 24 * 3600, clock=lambda: now[0])
    first = trouver_communes("Nantua", fetch=cached)
    assert trouver_communes("Nantua", fetch=cached) == first and len(api.calls) == 1
    now[0] += 7 * 24 * 3600 + 1
    trouver_communes("Nantua", fetch=cached)
    assert len(api.calls) == 2


def test_cache_stores_nothing_but_api_answers(tmp_path):
    cached = CachedFetch(FakeApi(), directory=tmp_path)
    trouver_communes("Nantua", fetch=cached)
    [entry] = list(tmp_path.glob("*.json"))
    assert set(json.loads(entry.read_text(encoding="utf-8"))) == {"saved_at", "data"}


# --- Mise en forme ----------------------------------------------------------------------

@pytest.mark.parametrize("value, expected", [("08:30:00", "8 h 30"), ("12:00:00", "12 h"), ("", "")])
def test_hour_format(value, expected):
    assert heure(value) == expected


def test_opening_range_with_comment_and_single_slot():
    plage = {"nom_jour_debut": "Samedi", "nom_jour_fin": "Samedi", "valeur_heure_debut_1": "09:00:00",
             "valeur_heure_fin_1": "12:00:00", "valeur_heure_debut_2": "", "valeur_heure_fin_2": "",
             "commentaire": "sur rendez-vous"}
    assert format_plage(plage) == "Samedi : 9 h – 12 h (sur rendez-vous)"


def test_parse_guichet_tolerates_empty_fields():
    guichet = parse_guichet({"id": "x", "nom": "Service", "adresse": None, "telephone": "", "plage_ouverture": "[]"})
    assert guichet.adresse == [] and guichet.horaires == [] and guichet.telephones == []


def test_sort_without_positions_keeps_town_first():
    a = parse_guichet({"id": "a", "nom": "B", "adresse": json.dumps([{"type_adresse": "Adresse", "code_postal": "1",
                                                                      "nom_commune": "Ailleurs"}])})
    b = parse_guichet({"id": "b", "nom": "A", "adresse": json.dumps([{"type_adresse": "Adresse", "code_postal": "1",
                                                                      "nom_commune": "Nantua"}])})
    assert [g.id for g in sort_guichets([a, b], "Nantua")] == ["b", "a"]


@pytest.mark.parametrize("text, pivot", [
    ("la Caf", "caf"), ("la sécu", "cpam"), ("l'Assurance maladie", "cpam"), ("le pôle emploi", "france_travail"),
    ("France Travail", "france_travail"), ("une maison France Services", "france_services"),
    ("la sous-préfecture", "sous_pref"), ("la préfecture", "prefecture"), ("les impôts", "sip"),
    ("la MDPH", "maison_handicapees"), ("la mairie", "mairie"), ("mon voisin", None),
])
def test_free_requests_map_to_pivot_codes(text, pivot):
    assert pivot_libre(text) == pivot


def test_cli_prints_counters(monkeypatch, capsys):
    api = FakeApi()
    monkeypatch.setattr(annuaire, "default_fetch", lambda: api)
    assert annuaire.main(["Nantua", "mairie"]) == 0
    out = capsys.readouterr().out
    assert "17 rue de l'Hôtel-de-Ville" in out and "Annuaire : Service-Public.gouv.fr / DILA" in out
    assert annuaire.main(["Zorglubville", "mairie"]) == 1


@pytest.mark.integration
def test_real_apis_nantua_town_hall(request, tmp_path):
    """Interroge les vraies API (gratuites) : lancer avec « uv run pytest -m integration »."""
    if "integration" not in (request.config.getoption("markexpr") or ""):
        pytest.skip("appelle les API de l'Annuaire : lancer avec -m integration")
    fetch = CachedFetch(directory=tmp_path)
    [commune] = trouver_communes("Nantua", fetch=fetch)
    guichets = guichets_competents(commune.code, "mairie", fetch=fetch, commune_nom=commune.nom)
    assert guichets and guichets[0].code_postal == "01130"


def test_two_consecutive_days_read_naturally():
    plage = {"nom_jour_debut": "Lundi", "nom_jour_fin": "Mardi", "valeur_heure_debut_1": "09:00:00",
             "valeur_heure_fin_1": "12:30:00"}
    assert format_plage(plage) == "Lundi et mardi : 9 h – 12 h 30"


def test_phone_description_is_kept():
    [caf] = guichets_competents("69383", "caf", fetch=FakeApi(), centre=(4.85, 45.76))
    assert any("étudiants" in phone for phone in caf.telephones)
