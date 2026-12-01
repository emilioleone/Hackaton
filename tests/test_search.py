from datetime import timedelta

import pytest

from src.database import Database, utc_now
from src.demo import seed_demo
from src.search.engine import SearchEngine, SearchState, resolution_state, search_state
from src.search.query import parse_query


@pytest.fixture
def engine(db):
    now = utc_now()
    seed_demo(db, now=now)
    with Database(db.path, read_only=True) as reader:
        yield SearchEngine(reader, is_simulated=True, now=now)


@pytest.mark.parametrize("query", [
    "000000001", "AIC: 000000001", "DemoCalma 100mg 10 compressa",
    "simulatina 10 compresse 100 mg", "SIMULATÍNA 100 MG", "DemoCalma 10 cpr",
    "Cerco la confezione di DemoCalma da 100 milligrammi",
    "simulatina da 100 mg in compresse", "codice AIC 000000001 da 100MG",
])
def test_resolves_package_and_only_published_offer(engine, query):
    result = engine.search(query)
    assert result.selected_drug.aic == "000000001"
    assert [offer.offer.offer_id for offer in result.offers] == ["demo-pass"]
    assert resolution_state(result) == SearchState.EXACT_MATCH
    assert search_state(result) == SearchState.RESULTS_AVAILABLE


def test_query_parser_keeps_dosage_and_package_size_distinct():
    parsed = parse_query("Cerco DemoCalma da 100 milligrammi, 10 cpr (AIC 000000001)")
    assert parsed.aic == "000000001"
    assert parsed.identity == ("democalma",)
    assert parsed.strengths_or_volumes == {("100", "mg")}
    assert parsed.package_size == {("10", "compresse")}
    assert parsed.pharmaceutical_form == {"compresse"}


def test_fuzzy_single_match_does_not_show_offers_until_confirmed(engine):
    query = "Cerco democlma da 100 mg"
    result = engine.search(query)
    assert search_state(result) == SearchState.CONFIRM_MATCH
    assert [drug.aic for drug in result.candidates] == ["000000001"]
    assert not result.selected_drug
    assert not result.offers
    assert engine.search(query, selected_aic="000000001").offers


@pytest.mark.parametrize("query", [
    "000000009", "1", "compresse", "100 mg", "DemoCalma 100 mg 20 compresse",
    "DemoCalma 300mg", "democlma 100 ml", "DemoCalma 20 mg", "demoCalma capsule",
    "fittizina 5mg/g", "AIC 000000001 da 200 mg", "AIC 00000001", '" OR * (',
])
def test_no_result_for_unknown_or_incompatible_attributes(engine, query):
    assert engine.search(query).selected_drug is None
    assert not engine.search(query).candidates


def test_disambiguation_requires_a_matching_selection(engine):
    result = engine.search("simulatina", selected_aic="000000003")
    assert result.needs_disambiguation
    assert not result.offers
    assert {drug.aic for drug in result.candidates} == {"000000001", "000000002"}
    selected = engine.search("simulatina", selected_aic="000000002")
    assert selected.selected_drug.aic == "000000002"
    assert not selected.offers
    assert search_state(selected) == SearchState.NO_VERIFIED_OFFERS


def test_ineligible_package_and_filtered_evidence(engine):
    result = engine.search("fittizina 5mg/ml soluzione flacone 20ml")
    assert result.selected_drug.online_sale_allowed is False
    assert search_state(result) == SearchState.NOT_ELIGIBLE
    assert not result.offers
    assert len(engine.evidence("000000001", "demo-pass")) == 5
    assert not engine.evidence("000000001", "demo-uncertain")
    assert engine.index_counts() == (4, 1, 3)
    stats = engine.index_stats()
    assert (stats.medicines, stats.packages, stats.sellers, stats.covered_packages) == (2, 3, 1, 1)
    assert stats.unverifiable == 2
    assert stats.reasons == {"Controllo negativo": 1, "Esiti incerti o incompleti": 2}


def test_expiration_applies_to_results_details_and_monitor(engine):
    expired = SearchEngine(engine.db, is_simulated=True, now=engine.now + timedelta(days=1))
    assert not expired.search("000000001").offers
    assert not expired.evidence("000000001", "demo-pass")
    assert expired.index_counts() == (4, 0, 4)


def test_refuses_simulated_database_in_real_mode(engine):
    with pytest.raises(ValueError, match="modalità"):
        SearchEngine(engine.db, is_simulated=False)
