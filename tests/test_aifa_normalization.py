import pytest

from src.ingestion.normalization import (
    BLOCKED_REGIMES, SUPPLY_MAPPING, normalize_administrative_status, normalize_name,
    normalize_supply, null_if_blank, parse_description, preliminary_eligibility,
)


@pytest.mark.parametrize("raw,expected", list(SUPPLY_MAPPING.items()))
def test_exact_supply_categories(raw, expected):
    assert normalize_supply(raw) == expected
    assert normalize_supply("  " + raw.upper() + "  ") == expected


@pytest.mark.parametrize("raw", [None, "", "  ", "N.D.", "OTC non documentato",
                                     "Medicinali non soggetti a prescrizione medica", "altro"])
def test_unknown_supply_never_inferred_from_substrings(raw):
    assert normalize_supply(raw) == "UNKNOWN"
    assert preliminary_eligibility("Autorizzata", normalize_supply(raw)) == "UNKNOWN"


@pytest.mark.parametrize("supply", sorted(BLOCKED_REGIMES))
def test_every_prescription_or_restricted_regime_blocked(supply):
    assert preliminary_eligibility("Autorizzata", supply) == "NOT_ELIGIBLE"
    assert preliminary_eligibility("UNKNOWN", supply) == "NOT_ELIGIBLE"


@pytest.mark.parametrize("supply", ["OTC", "SOP", "UNKNOWN"])
def test_suspended_blocks_even_without_supply_evidence(supply):
    assert preliminary_eligibility("Sospesa", supply) == "NOT_ELIGIBLE"


def test_missing_status_and_archive_are_fail_safe():
    assert normalize_administrative_status(None) == "UNKNOWN"
    assert normalize_administrative_status("non riconosciuto") == "UNKNOWN"
    assert normalize_administrative_status(" Sospesa ") == "Sospesa"
    assert preliminary_eligibility("UNKNOWN", "SOP") == "UNKNOWN"
    assert preliminary_eligibility("Autorizzata", "OTC") == "ELIGIBLE"
    assert preliminary_eligibility("Autorizzata", "SOP", active=False) == "NOT_ELIGIBLE"


@pytest.mark.parametrize("text,form,dose,unit,size,package_unit", [
    ("500 MG COMPRESSE-10 COMPRESSE", "Compressa", 500, "mg", 10, "compresse"),
    ("1000 MG COMPRESSE EFFERVESCENTI - 12 COMPRESSE", "Compressa effervescente", 1000, "mg", 12, "compresse"),
    ("0,5 MG CPR - 30 CPR", None, 0.5, "mg", 30, "compresse"),
    ("2 G GRANULATO - 20 BUSTINE", "Granulato", 2, "g", 20, "bustine"),
    ("100 MICROGRAMMI CAPSULE - 30 CAPSULE", "Capsula rigida", 100, "microgrammi", 30, "capsule"),
    ("50 MCG CAPSULE - 10 CPS", None, 50, "microgrammi", 10, "capsule"),
    ("120 MG/5 ML SCIROPPO - FLACONE DA 120 ML", "Sciroppo", 120, "mg/5 ml", 120, "ml"),
    ("10 MG/ML SOLUZIONE - 12 SACCHE DA 50 ML", "Soluzione per infusione", 10, "mg/ml", 12, "sacche"),
    ("2% CREMA - TUBO DA 30 G", "Crema", 2, "%", 30, "g"),
    ("62, 5 MG SUPPOSTE - 10 SUPPOSTE", "Supposta", 62.5, "mg", 10, "supposte"),
    ("500 MILLIGRAMMI COMPRESSE - 20 COMPRESSE", "Compressa", 500, "mg", 20, "compresse"),
    ("50 µG CAPSULE - 10 CAPSULE", "Capsula", 50, "microgrammi", 10, "capsule"),
])
def test_literal_parsing_separates_dose_and_pack(text, form, dose, unit, size, package_unit):
    result = parse_description(text, form)
    assert result["dosage_value"] == dose
    assert result["dosage_unit"] == unit
    assert result["package_size"] == size
    assert result["package_unit"] == package_unit


@pytest.mark.parametrize("text", [None, "", "30 G CREMA", "10 ML SOLUZIONE ORALE",
                                     "10/20 MG COMPRESSE", "5 + 10 MG COMPRESSE",
                                     "500 MG + 30 MG COMPRESSE", "1.000 MG COMPRESSE",
                                     "200 CH GRANULI- 1 CONTENITORE MONODOSE IN PP DA 1 G"])
def test_ambiguous_or_packaging_mass_is_not_dosage(text):
    result = parse_description(text)
    assert result["dosage_value"] is None
    assert result["dosage_unit"] is None
    assert result["parsing_notes"]["dosage_reason"] != "parsed_literal_description"


def test_multiple_ingredients_and_multipack_preserve_unknowns():
    result = parse_description("500 MG + 30 MG COMPRESSE - 20 COMPRESSE", "Compressa", multi_ingredient=True)
    assert result["dosage_value"] is None and result["dosage_text"] is None
    assert result["parsing_status"] == "MULTI_INGREDIENT"
    assert result["package_size"] == 20
    result = parse_description("500 MG COMPRESSE - 2 X 10 COMPRESSE", "Compressa")
    assert result["dosage_value"] == 500
    assert result["package_size"] is None
    assert result["parsing_notes"]["package_reason"] == "multipack_expression_not_resolved"


def test_normalized_name_does_not_mutate_original():
    original = "  Città   FARMACO  "
    assert normalize_name(original) == "citta farmaco"
    assert original == "  Città   FARMACO  "
    assert null_if_blank("  ") is None
