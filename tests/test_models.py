from datetime import datetime

import pytest
from pydantic import ValidationError

from src.models import Drug, RawOffer, SearchResult


def test_aic_keeps_leading_zeroes(db):
    drug = db.list_drugs()[0]
    assert len(drug.aic) == 9 and drug.aic.startswith("0")
    for bad in (1, "123", "abcdefghi"):
        with pytest.raises(ValidationError):
            Drug.model_validate({**drug.model_dump(), "aic": bad})


def test_naive_dates_and_extra_fields_rejected(db):
    values = db.list_drugs()[0].model_dump()
    with pytest.raises(ValidationError):
        Drug.model_validate({**values, "source_retrieved_at": datetime(2026, 1, 1)})
    with pytest.raises(ValidationError):
        Drug.model_validate({**values, "typo": True})


@pytest.mark.parametrize("changes", [{"price_cents": -1}, {"price_cents": 1.5},
                                     {"url": "http://farmacia-demo.invalid/a"}])
def test_invalid_offer_values(db, now, changes):
    raw = db.read_verified_offers("000000001", now=now)[0].offer
    with pytest.raises(ValidationError):
        RawOffer.model_validate({**raw.model_dump(), **changes})


def test_search_disambiguation_contract(db, now):
    candidates = tuple(d for d in db.list_drugs() if d.commercial_name.startswith("DemoCalma"))
    result = SearchResult(query="DemoCalma", candidates=candidates, needs_disambiguation=True)
    assert not result.offers and result.selected_drug is None
    offers = tuple(db.read_verified_offers("000000001", now=now))
    with pytest.raises(ValidationError):
        SearchResult(query="DemoCalma", candidates=candidates, needs_disambiguation=True, offers=offers)
    with pytest.raises(ValidationError):
        SearchResult(query="DemoCalma", selected_drug=candidates[1], offers=offers)
