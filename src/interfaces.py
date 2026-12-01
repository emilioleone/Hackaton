"""Interfacce pubbliche da implementare nei cinque moduli, senza I/O implicito."""

from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Protocol

from src.models import Drug, DrugIngredient, RawOffer, SearchResult, Seller, VerificationCheck


class IngestionService(Protocol):
    def fetch_snapshot(self, source_url: str, destination: Path) -> Path:
        """Offline: acquisisce uno snapshot ufficiale con provenienza; errori espliciti."""
        ...

    def load_drugs(self, source: Path) -> tuple[Sequence[Drug], Sequence[DrugIngredient]]:
        """Offline: normalizza uno snapshot ufficiale locale, mantenendo provenienza e AIC."""
        ...

    def load_sellers(self, source: Path) -> Sequence[Seller]:
        """Offline: normalizza lo snapshot locale del registro ministeriale."""
        ...


class CrawlerService(Protocol):
    def crawl(self, seller: Seller, drugs: Sequence[Drug]) -> Iterable[RawOffer]:
        """Solo job offline: cataloghi autorizzati, rate limit e policy sorgente; mai pubblicare."""
        ...


class VerificationService(Protocol):
    def verify(self, offer: RawOffer, drug: Drug, ingredients: Sequence[DrugIngredient],
               seller: Seller, *, subject_hash: str, now: datetime) -> Sequence[VerificationCheck]:
        """Offline: un esito per controllo obbligatorio, evidenza e scadenza; errori = uncertain/fail.

        Il chiamante ottiene subject_hash dal DB, salva gli esiti con record_check(), quindi
        invoca publish_offer(). Nessun servizio può scrivere direttamente verified_index.
        """
        ...


class SearchService(Protocol):
    def search(self, query: str, *, selected_aic: str | None = None) -> SearchResult:
        """Online, solo dati locali: FTS5/RapidFuzz, disambiguazione, indice verificato.

        Cercare nome, ingredienti, AIC, dosaggio, formulazione e confezione. Nessuna
        scelta automatica tra confezioni ambigue e nessuna chiamata di rete.
        """
        ...


class UIService(Protocol):
    def render(self, search: SearchService) -> None:
        """Visualizza ricerca, scelta confezione, offerte, provenienza e stato simulato."""
        ...
