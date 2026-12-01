"""Regole deterministiche conservative; nessuna inferenza terapeutica o uso di LLM."""

import re
import unicodedata

POLICY_SOURCES = (
    "https://www.aifa.gov.it/regime-di-fornitura-dei-farmaci",
    "https://www.salute.gov.it/new/it/tema/farmacie/autorizzazione-alla-vendita-line/",
)
# Uguaglianza della descrizione completa osservata nel CSV, non sottostringhe.
SUPPLY_MAPPING = {
    "Medicinali non soggetti a prescrizione medica, da banco.": "OTC",
    "Medicinali non soggetti a prescrizione medica ma non da banco": "SOP",
    "Medicinali soggetti a prescrizione medica": "RR",
    "Medicinali soggetti a prescrizione medica da rinnovare volta per volta": "RNR",
    "Medicinali soggetti a prescrizione medica speciale con Ricetta Ministeriale a Ricalco": "RMR",
    "Medicinali soggetti a prescrizione medica limitativa, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti": "RRL",
    "Medicinali soggetti a prescrizione medica limitativa, da rinnovare volta per volta, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti": "RNRL",
    "Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente in ambiente ospedaliero o in una struttura ad esso assimilabile": "OSP",
    "Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente dallo specialista": "USPL",
}
BLOCKED_REGIMES = frozenset(SUPPLY_MAPPING.values()) - {"OTC", "SOP"}


def null_if_blank(value: str | None) -> str | None:
    return value.strip() if value is not None and value.strip() else None


def normalize_name(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    text = "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


_SUPPLY_LOOKUP = {normalize_name(key): value for key, value in SUPPLY_MAPPING.items()}


def normalize_supply(value: str | None) -> str:
    return _SUPPLY_LOOKUP.get(normalize_name(value), "UNKNOWN")


def normalize_administrative_status(value: str | None) -> str:
    return {"autorizzata": "Autorizzata", "sospesa": "Sospesa"}.get(normalize_name(value), "UNKNOWN")


def preliminary_eligibility(status: str, supply: str, *, active: bool = True) -> str:
    if not active or status == "Sospesa" or supply in BLOCKED_REGIMES:
        return "NOT_ELIGIBLE"
    if status == "Autorizzata" and supply in {"OTC", "SOP"}:
        return "ELIGIBLE"
    return "UNKNOWN"


NUM = r"\d+(?:[.,]\s*\d+)?"
MASS = r"(?:MICROGRAMMI|MICROGRAMMO|MILLIGRAMMI|MILLIGRAMMO|GRAMMI|GRAMMO|MCG|MG|[µμU]G|G)"
VOLUME = r"(?:MILLILITRI|MILLILITRO|ML)"
DOSE = re.compile(rf"(?<![\d.,])(?P<value>{NUM})\s*(?P<unit>{MASS}|%)(?![A-Z])"
                  rf"(?:\s*/\s*(?P<den_value>{NUM})?\s*(?P<den_unit>{VOLUME}|G)(?![A-Z]))?", re.I)
VOLUME_PATTERN = re.compile(rf"(?<![\d.,])(?P<value>{NUM})\s*(?P<unit>{VOLUME})(?![A-Z])", re.I)
PIECES = r"COMPRESSE|COMPRESSA|CPR|CP|CAPSULE|CAPSULA|CPS|BUSTINE|BUSTINA|BST|SUPPOSTE|SUPPOSTA|FIALE|FIALA|FLACONI|FLACONE|SACCHE|SACCA|SIRINGHE|SIRINGA"
PIECE_PATTERN = re.compile(rf"(?<![\d.,])(?P<value>\d+)\s*(?P<unit>{PIECES})\b", re.I)
REVERSE_PIECE_PATTERN = re.compile(rf"\b(?P<unit>{PIECES})\s+(?P<value>\d+)\b(?!\s*(?:{MASS}|{VOLUME}|%)(?![A-Z]))", re.I)
CONTAINER_CONTEXT = re.compile(r"\b(?:TUBO|TUBETTO|TUBETTI|VASO|VASETTO|FLACONE|FLACONI|BUSTINA|BUSTINE|CONTENITORE|SACCA|SACCHE|SIRINGA|FIALA|FIALE)\b[^;\-]{0,20}$", re.I)
UNIT_CANONICAL = {
    "mg": "mg", "milligrammi": "mg", "milligrammo": "mg",
    "g": "g", "grammi": "g", "grammo": "g",
    "mcg": "microgrammi", "ug": "microgrammi", "µg": "microgrammi", "μg": "microgrammi",
    "microgrammi": "microgrammi", "microgrammo": "microgrammi",
    "ml": "ml", "millilitri": "ml", "millilitro": "ml", "%": "%",
}
PIECE_CANONICAL = {}
for _unit, _aliases in {
    "compresse": ("compressa", "compresse", "cp", "cpr"),
    "capsule": ("capsula", "capsule", "cps"), "bustine": ("bustina", "bustine", "bst"),
    "supposte": ("supposta", "supposte"), "fiale": ("fiala", "fiale"),
    "flaconi": ("flacone", "flaconi"), "sacche": ("sacca", "sacche"),
    "siringhe": ("siringa", "siringhe"),
}.items():
    PIECE_CANONICAL.update(dict.fromkeys(_aliases, _unit))


def number(value: str) -> float | None:
    # Un punto seguito da tre cifre può essere decimale o separatore migliaia.
    if re.fullmatch(r"\d+\.\d{3}", value.strip()):
        return None
    return float(re.sub(r"\s+", "", value).replace(",", "."))


def pharmaceutical_form(form: str | None, description: str) -> str | None:
    official = normalize_name(form)
    if official not in (None, "non nota", "n.d."):
        if official == "compressa":
            return "compresse"
        if official == "capsula":
            return "capsule"
        return official
    text = description.casefold()
    for pattern, result in ((r"\b(?:compresse|compressa|cpr|cp)\b", "compresse"),
                            (r"\b(?:capsule|capsula|cps)\b", "capsule"),
                            (r"\bsciroppo\b", "sciroppo"), (r"\bcrema\b", "crema")):
        if re.search(pattern, text):
            return result
    return None


def parse_description(description: str | None, form: str | None = None, *, multi_ingredient: bool = False) -> dict:
    text = description or ""
    result = dict(dosage_text=None, dosage_value=None, dosage_unit=None,
                  pharmaceutical_form=pharmaceutical_form(form, text), package_size=None, package_unit=None)
    notes = {"dosage_reason": "no_unambiguous_mass_or_concentration", "package_reason": "no_unambiguous_package"}
    unsupported_potency = bool(re.search(r"\b(?:\d+\s*(?:CH|DH|LM|K|MK|CK)|[DCK]\s*\d+)\b", text, re.I))
    matches, package_mass = [], []
    for match in DOSE.finditer(text):
        unit = UNIT_CANONICAL[match["unit"].casefold()]
        prefix = text[max(0, match.start()-30):match.start()]
        semisolid = any(s in (result["pharmaceutical_form"] or "") for s in ("crema", "unguento", "gel", "pasta"))
        if not match["den_unit"] and unit == "g" and (CONTAINER_CONTEXT.search(prefix) or semisolid or unsupported_potency):
            package_mass.append((number(match["value"]), "g"))
            continue
        matches.append(match)
    candidates = []
    for match in matches:
        value = number(match["value"])
        unit = UNIT_CANONICAL[match["unit"].casefold()]
        if match["den_unit"]:
            denominator = number(match["den_value"]) if match["den_value"] else 1.0
            if denominator is None or denominator <= 0:
                value = None
            den_unit = UNIT_CANONICAL[match["den_unit"].casefold()]
            unit += "/" + (f"{denominator:g} " if denominator not in (1, None) else "") + den_unit
        candidates.append((value, unit, match.group()))
    shared_unit_expression = any(re.search(r"\d\s*[/+]\s*$", text[max(0, m.start()-20):m.start()]) for m in matches)
    if multi_ingredient:
        notes["dosage_reason"] = "multiple_ingredients_no_scalar_assignment"
        notes["dose_candidates"] = [c[2] for c in candidates]
    elif unsupported_potency:
        notes["dosage_reason"] = "unsupported_potency_not_a_mass_dose"
    elif (len({(v, u) for v, u, _ in candidates}) == 1 and candidates[0][0] is not None
          and candidates[0][0] > 0 and not shared_unit_expression):
        value, unit, literal = candidates[0]
        result.update(dosage_text=literal, dosage_value=value, dosage_unit=unit)
        notes["dosage_reason"] = "parsed_literal_description"
    elif candidates:
        notes["dosage_reason"] = "ambiguous_multiple_doses_or_number_format"
        notes["dose_candidates"] = [c[2] for c in candidates]

    piece_candidates = set()
    for pattern in (PIECE_PATTERN, REVERSE_PIECE_PATTERN):
        for match in pattern.finditer(text):
            value = int(match["value"])
            if value > 0:
                piece_candidates.add((value, PIECE_CANONICAL[match["unit"].casefold()]))
    primary = {c for c in piece_candidates if c[1] in {"compresse", "capsule", "bustine", "supposte"}}
    containers = {c for c in piece_candidates if c[1] not in {"compresse", "capsule", "bustine", "supposte"}}
    volumes = set()
    for match in VOLUME_PATTERN.finditer(text):
        if any(d.start() <= match.start() < d.end() for d in matches):
            continue  # esclude il denominatore del dosaggio
        value = number(match["value"])
        if value is not None and value > 0:
            volumes.add((value, "ml"))
    if primary:
        package_candidates = primary
    elif len(containers) == 1 and next(iter(containers))[0] > 1:
        package_candidates = containers
    elif volumes:
        package_candidates = volumes
    elif package_mass:
        package_candidates = {c for c in package_mass if c[0] is not None and c[0] > 0}
    else:
        package_candidates = containers
    if re.search(r"\d+\s*[xX×]\s*\d+", text):
        notes["package_reason"] = "multipack_expression_not_resolved"
    elif len(package_candidates) == 1:
        result["package_size"], result["package_unit"] = next(iter(package_candidates))
        notes["package_reason"] = "parsed_literal_description"
    elif package_candidates:
        notes["package_reason"] = "ambiguous_multiple_package_sizes"
    if multi_ingredient:
        result["parsing_status"] = "MULTI_INGREDIENT"
    elif result["dosage_value"] is not None and result["package_size"] is not None and result["pharmaceutical_form"]:
        result["parsing_status"] = "PARSED"
    elif any(value is not None for value in result.values()):
        result["parsing_status"] = "PARTIAL"
    else:
        result["parsing_status"] = "NOT_DETERMINABLE"
    result["parsing_notes"] = notes
    return result
