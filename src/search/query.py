from dataclasses import dataclass
import re
import unicodedata

AIC = re.compile(r"(?<!\w)(?:aic[\s:.#-]*)?([0-9]{9}|[1-9][0-9]{7})(?!\w)", re.I)
_TOKEN = re.compile(r"\d+(?:[.,]\d+)?|[^\W\d_]+")
_CONCENTRATION = re.compile(r"\d+(?:[.,]\d+)?\s*[^\W\d_]+\s*/\s*(?:\d+(?:[.,]\d+)?\s*)?[^\W\d_]+")
_ALIASES = {
    "compressa": "compresse", "cpr": "compresse", "capsula": "capsule",
    "cps": "capsule", "bustina": "bustine", "flaconi": "flacone",
    "fiala": "fiale", "supposta": "supposte", "soluzioni": "soluzione",
    "sciroppi": "sciroppo", "milligrammi": "mg", "milligrammo": "mg",
    "millilitri": "ml", "millilitro": "ml", "microgrammi": "mcg",
    "microgrammo": "mcg", "μg": "mcg", "ug": "mcg", "iu": "ui",
    "grammo": "g", "grammi": "g",
}
UNITS = {"mg", "mcg", "g", "kg", "ml", "l", "ui", "mmol"}
FORMS = {
    "compresse", "capsule", "bustine", "flacone", "fiale", "supposte", "soluzione",
    "sciroppo", "crema", "gocce", "spray", "gel", "polvere", "sospensione", "cerotto",
}
_STOP = {
    "cerco", "cerca", "sto", "cercando", "vorrei", "mostrami", "trovami",
    "la", "il", "lo", "le", "una", "un", "di", "da", "in", "del", "della",
    "con", "per", "confezione", "confezioni", "codice", "medicinale", "farmaco",
    "dello",
}


def tokens(value: str | None) -> tuple[str, ...]:
    value = unicodedata.normalize("NFKD", (value or "").casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return tuple(_ALIASES.get(token, token.replace(",", ".")) for token in _TOKEN.findall(value))


def measures(words: tuple[str, ...], units: set[str]) -> frozenset[tuple[str, str]]:
    return frozenset(
        (number, unit) for number, unit in zip(words, words[1:])
        if number[0].isdigit() and unit in units
    )


def concentrations(value: str | None) -> frozenset[tuple[str, ...]]:
    return frozenset(tokens(match.group()) for match in _CONCENTRATION.finditer(value or ""))


@dataclass(frozen=True)
class ParsedQuery:
    aic: str | None
    words: tuple[str, ...]
    identity: tuple[str, ...]
    strengths_or_volumes: frozenset[tuple[str, str]]
    package_size: frozenset[tuple[str, str]]
    pharmaceutical_form: frozenset[str]
    concentrations: frozenset[tuple[str, ...]]
    invalid_aic: bool


def parse_query(query: str) -> ParsedQuery:
    codes = AIC.findall(query)
    content = AIC.sub(" ", query)
    words = tuple(word for word in tokens(content) if word not in _STOP)
    return ParsedQuery(
        aic=codes[0].zfill(9) if len(codes) == 1 else None,
        words=words,
        identity=tuple(word for word in words if not word[0].isdigit() and word not in UNITS | FORMS),
        strengths_or_volumes=measures(words, UNITS),
        package_size=measures(words, FORMS),
        pharmaceutical_form=frozenset(words) & FORMS,
        concentrations=concentrations(content),
        invalid_aic=len(codes) > 1 or "aic" in words,
    )
