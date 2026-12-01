"""Contratti dati v1. Nessun campo opzionale implica un controllo superato."""

from datetime import datetime
from enum import Enum
from typing import Annotated
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AIC = Annotated[str, Field(pattern=r"^[0-9]{9}$")]
Text = Annotated[str, Field(min_length=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    @field_validator("*", mode="after")
    @classmethod
    def aware_dates(cls, value):
        if isinstance(value, datetime) and value.utcoffset() is None:
            raise ValueError("Le date devono includere la timezone")
        return value


class Drug(Model):
    aic: AIC
    commercial_name: Text
    dosage: Text | None = None
    formulation: Text | None = None
    package: Text | None = None
    online_sale_allowed: bool | None = None
    source_url: Text
    source_retrieved_at: datetime
    is_simulated: bool = False


class DrugIngredient(Model):
    drug_aic: AIC
    ingredient: Text
    strength: str | None = None


class Seller(Model):
    seller_id: Text
    name: Text
    domain: Text
    authorization_reference: str | None = None
    authorized: bool | None = None
    source_url: Text
    source_retrieved_at: datetime
    is_simulated: bool = False

    @field_validator("domain")
    @classmethod
    def hostname_only(cls, value):
        value = value.lower()
        if "." not in value or any(c in value for c in "/:@?# "):
            raise ValueError("domain deve essere un hostname senza schema o percorso")
        return value


class RawOffer(Model):
    offer_id: Text
    drug_aic: AIC
    seller_id: Text
    url: Text
    title: Text
    price_cents: int | None = Field(default=None, ge=0, strict=True)
    currency: str = "EUR"
    available: bool | None = None
    captured_at: datetime
    is_simulated: bool = False

    @field_validator("url")
    @classmethod
    def https_url(cls, value):
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("L'offerta richiede un URL HTTPS senza credenziali")
        return value


class CheckName(str, Enum):
    SELLER_AUTHORIZATION = "seller_authorization"
    DOMAIN_MATCH = "domain_match"
    DRUG_IDENTITY = "drug_identity"
    ONLINE_SALE_ELIGIBILITY = "online_sale_eligibility"
    OFFER_CONSISTENCY = "offer_consistency"


REQUIRED_CHECKS = frozenset(CheckName)


class CheckStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNCERTAIN = "uncertain"


class VerificationCheck(Model):
    offer_id: Text
    check_name: CheckName
    status: CheckStatus
    subject_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    evidence_reference: Text
    details: Text
    checked_at: datetime
    valid_until: datetime
    is_simulated: bool = False

    @model_validator(mode="after")
    def valid_interval(self):
        if self.valid_until <= self.checked_at:
            raise ValueError("valid_until deve essere successivo a checked_at")
        return self


class VerifiedOffer(Model):
    """Record pubblicato; costruire il modello non pubblica né certifica un'offerta."""

    offer: RawOffer
    verified_at: datetime
    expires_at: datetime
    subject_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class SearchResult(Model):
    query: Text
    candidates: tuple[Drug, ...] = ()
    selected_drug: Drug | None = None
    offers: tuple[VerifiedOffer, ...] = ()
    needs_disambiguation: bool = False

    @model_validator(mode="after")
    def consistent_resolution(self):
        if self.needs_disambiguation:
            if len(self.candidates) < 2 or self.selected_drug is not None or self.offers:
                raise ValueError("La disambiguazione richiede candidati e nessuna offerta")
        if self.offers and self.selected_drug is None:
            raise ValueError("Le offerte richiedono una confezione selezionata")
        if self.selected_drug and any(o.offer.drug_aic != self.selected_drug.aic for o in self.offers):
            raise ValueError("Offerte riferite a una confezione diversa")
        return self
