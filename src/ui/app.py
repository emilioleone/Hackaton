"""Interfaccia locale per la ricerca informativa nel catalogo PharmaSafe."""

import os
import re
import sqlite3
from datetime import datetime
from html import escape
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit

import streamlit as st

from src.database import Database, utc_now
from src.interfaces import SearchService
from src.models import REQUIRED_CHECKS, CheckName, CheckStatus, Drug, Seller, VerifiedOffer
from src.search.engine import SearchEngine, SearchState, search_state
from src.ui import education

_CHECK_LABELS = {
    CheckName.SELLER_AUTHORIZATION: ("Autorizzazione del venditore", "Il registro indica che il venditore è autorizzato."),
    CheckName.DOMAIN_MATCH: ("Corrispondenza del dominio", "Il sito dell’offerta corrisponde al dominio registrato."),
    CheckName.DRUG_IDENTITY: ("Identità del medicinale", "L’offerta è associata alla confezione selezionata."),
    CheckName.ONLINE_SALE_ELIGIBILITY: ("Idoneità alla vendita online", "I dati disponibili consentono la vendita online per questa confezione."),
    CheckName.OFFER_CONSISTENCY: ("Coerenza dell’offerta", "I dati dell’offerta sono coerenti con la confezione."),
}
_OUTCOME_LABELS = {"pass": "Superato", "fail": "Negativo", "uncertain": "Incerto"}
_STYLESHEET = Path(__file__).with_name("style.css")
_MONEY = re.compile(
    r"(?i)(?:\b(?:prezzo|price(?:_cents)?|importo)(?:\s+in\s+centesimi)?\s*[:=]\s*"
    r"|(?:€|\bEUR\b)\s*)\d+(?:[.,]\d+)*\s*(?:€|\bEUR\b)?"
    r"|\d+(?:[.,]\d+)*\s*(?:€|\bEUR\b|\beuro\b)"
)


def _package(drug: Drug) -> str:
    return " · ".join(str(value) for value in (drug.dosage, drug.formulation, drug.package, f"AIC {drug.aic}") if value)


def _web_source(value: str) -> bool:
    try:
        url = urlsplit(value)
        return (
            url.scheme == "https" and bool(url.hostname)
            and url.username is None and url.password is None
            and not url.hostname.rstrip(".").lower().endswith(".invalid")
            and not any(char.isspace() or char == "\\" for char in value)
        )
    except ValueError:
        return False


def _seller_source(seller: Seller, offer_id: str) -> None:
    if seller.is_simulated:
        key = f"source:{offer_id}"
        is_open = st.session_state.get("open_seller_source") == offer_id
        label = "Chiudi la fonte simulata" if is_open else "Consulta la fonte simulata"
        st.button(label, key=key, type="primary", on_click=_set_source,
                  args=(None if is_open else offer_id,))
        if st.session_state.get("open_seller_source") == offer_id:
            with st.container(key=f"pharmasafe_source_{offer_id}"):
                st.markdown("**Scheda della fonte simulata**")
                st.text(seller.source_url)
                st.caption(
                    f"{seller.authorization_reference} · "
                    f"Acquisita il {seller.source_retrieved_at:%d/%m/%Y %H:%M} UTC"
                )
    elif _web_source(seller.source_url):
        st.link_button("Apri la fonte del venditore ↗", seller.source_url, type="primary")
    else:
        st.caption("Collegamento alla fonte non disponibile.")


def _set_source(offer_id: str | None) -> None:
    st.session_state["open_seller_source"] = offer_id


def _shop_link(drug: Drug, seller: Seller, result: VerifiedOffer, checks) -> None:
    """Collega solo la pagina prodotto dell'offerta pubblicata, mai URL ricostruiti."""
    offer = result.offer
    now = utc_now()
    valid = (
        not any((drug.is_simulated, seller.is_simulated, offer.is_simulated))
        and drug.online_sale_allowed is True and seller.authorized is True
        and offer.drug_aic == drug.aic and offer.seller_id == seller.seller_id
        and _web_source(offer.url) and urlsplit(offer.url).hostname == seller.domain
        and result.verified_at <= now < result.expires_at
        and len(checks) == len(REQUIRED_CHECKS)
        and {check.check_name for check in checks} == REQUIRED_CHECKS
        and all(check.status == CheckStatus.PASS and not check.is_simulated
                and check.offer_id == offer.offer_id and check.subject_hash == result.subject_hash
                and check.checked_at <= now < check.valid_until for check in checks)
    )
    if valid:
        st.link_button("Vai all’offerta sul sito della farmacia ↗", offer.url, type="primary")
        st.caption("Confezione selezionata · acquisto sul sito del venditore autorizzato.")
    elif offer.is_simulated:
        st.caption("Offerta dimostrativa: nessun collegamento di acquisto reale.")


def _offer(engine: SearchEngine, drug: Drug, result: VerifiedOffer) -> None:
    offer = result.offer
    seller = engine.seller(offer.seller_id)
    checks = engine.evidence(offer.drug_aic, offer.offer_id)
    with st.container(border=True, key=f"pharmasafe_offer_{offer.offer_id}"):
        status = "Controlli superati · demo" if offer.is_simulated else "Controlli superati"
        st.markdown(
            '<div class="ps-offer-head"><span class="ps-offer-icon" aria-hidden="true">✓</span>'
            f'<div><h3>{escape(seller.name)}</h3><span>{escape(seller.domain)}</span></div>'
            f'<span class="ps-status">{status}</span></div>',
            unsafe_allow_html=True,
        )
        st.subheader(drug.commercial_name)
        st.caption(f"{drug.dosage} · {drug.package}")
        _shop_link(drug, seller, result, checks)
        _seller_source(seller, offer.offer_id)
        last_check = max((check.checked_at for check in checks), default=result.verified_at)
        st.markdown(
            '<dl class="ps-specs ps-offer-dates">'
            f'<div><dt>Ultimo controllo</dt><dd>{last_check:%d/%m/%Y %H:%M} UTC</dd></div>'
            f'<div><dt>Validità documentale</dt><dd>{result.expires_at:%d/%m/%Y %H:%M} UTC</dd></div>'
            '</dl>',
            unsafe_allow_html=True,
        )
        with st.expander("Perché questa offerta viene mostrata?"):
            st.caption(
                f"Pubblicata il {result.verified_at:%d/%m/%Y %H:%M} UTC · "
                f"Riferimento {seller.authorization_reference}"
            )
            for check in checks:
                title, description = _CHECK_LABELS[check.check_name]
                st.markdown(f"**{title}**")
                context = description if not offer.is_simulated else "Controllo su dati sintetici"
                st.caption(f"{_OUTCOME_LABELS[check.status.value]} · {context}")
                st.text(_MONEY.sub("[importo omesso]", check.details))
                st.text(check.evidence_reference)
                st.caption(
                    f"Controllato il {check.checked_at:%d/%m/%Y %H:%M} UTC · "
                    f"Valido fino al {check.valid_until:%d/%m/%Y %H:%M} UTC"
                )


def _submit(query: str) -> None:
    st.session_state["submitted_query"] = query.strip()
    _select_package(None)


def _select_package(aic: str | None) -> None:
    st.session_state["selected_aic"] = aic
    st.session_state.pop("open_seller_source", None)


def _search_results(engine: SearchEngine, search: SearchService, query: str) -> None:
    start = perf_counter()
    result = search.search(query, selected_aic=st.session_state.get("selected_aic"))
    latency = (perf_counter() - start) * 1000
    history = st.session_state.get("search_latency_ms", [])
    st.session_state["search_latency_ms"] = [*history[-99:], latency]
    state = search_state(result)
    if state in {SearchState.AMBIGUOUS, SearchState.CONFIRM_MATCH}:
        st.text(f"Ricerca: {query} · Confezioni individuate: {len(result.candidates)}")
        st.header(
            "A quale confezione sei interessato?" if state == SearchState.AMBIGUOUS
            else "Confermi questa confezione?"
        )
        candidates = result.candidates
        if len(candidates) > 25:
            pages = (len(candidates) + 24) // 25
            page = st.selectbox("Pagina confezioni", range(pages),
                                format_func=lambda value: f"{value + 1} di {pages}",
                                key=f"candidate_page:{query}")
            candidates = candidates[page * 25:(page + 1) * 25]
        for drug in candidates:
            with st.container(border=True, key=f"pharmasafe_candidate_{drug.aic}"):
                st.text(drug.commercial_name)
                st.text(_package(drug))
                ingredients = ", ".join(engine.ingredients(drug.aic))
                if ingredients:
                    st.text(f"Principi attivi: {ingredients}")
                if drug.online_sale_allowed is False:
                    st.error("Vendita online non ammessa")
                elif drug.online_sale_allowed is None:
                    st.warning("Vendibilità online da determinare")
                else:
                    st.caption("Vendibilità online ammessa da catalogo")
                st.button(
                    "Esplora confezione", key=f"package:{drug.aic}",
                    on_click=_select_package, args=(drug.aic,),
                )
        return
    drug = result.selected_drug
    if state == SearchState.NOT_FOUND:
        st.info("Nessuna confezione identificata nel catalogo. Prova il nome, il principio attivo o un AIC di 9 cifre.")
        return

    if st.session_state.get("selected_aic"):
        st.button("Cambia confezione", on_click=_select_package, args=(None,))
    with st.container(border=True, key="pharmasafe_package"):
        st.header(drug.commercial_name)
        ingredients = ", ".join(engine.ingredients(drug.aic))
        specs = (
            ("Principi attivi", ingredients), ("Dosaggio", drug.dosage or "Non determinabile dai dati disponibili"),
            ("Formulazione", drug.formulation), ("Confezione", drug.package),
            ("Codice AIC", drug.aic),
        )
        cells = "".join(f"<div><dt>{label}</dt><dd>{escape(value)}</dd></div>"
                        for label, value in specs if value)
        st.markdown(f'<dl class="ps-specs">{cells}</dl>', unsafe_allow_html=True)
        with st.expander("Fonte del catalogo"):
            st.text(drug.source_url)
            st.caption(f"Acquisita il {drug.source_retrieved_at:%d/%m/%Y %H:%M} UTC")
        if drug.online_sale_allowed is True:
            st.caption("Vendibilità online ammessa da catalogo")
    if state == SearchState.NOT_ELIGIBLE:
        st.error("Vendita online non ammessa per questa confezione secondo il catalogo disponibile.")
        reason = engine.block_reason(drug.aic)
        st.caption(reason or "Il motivo specifico del blocco non è documentato nei dati correnti.")
    elif state == SearchState.ELIGIBILITY_UNKNOWN:
        st.warning("Informazioni insufficienti per stabilire se la vendita online è ammessa.")
    elif state == SearchState.NO_VERIFIED_OFFERS:
        st.info("Nessuna offerta pubblicata con tutti i controlli validi per questa confezione. Il dato riguarda l’indice PharmaSafe.")
        st.caption("I link agli shop compariranno quando saranno disponibili offerte verificate per questo AIC.")
    else:
        st.header("Offerte consultabili")
        for offer in result.offers:
            _offer(engine, drug, offer)


def _date(value: str) -> str:
    return f"{datetime.fromisoformat(value):%d/%m/%Y %H:%M} UTC"


def _monitor(engine: SearchEngine) -> None:
    st.header("Index Monitor")
    stats = engine.index_stats()
    for column, label, count in zip(
        st.columns(3), ("Analizzate", "Consultabili", "Escluse"), (stats.analyzed, stats.admitted, stats.excluded)
    ):
        column.metric(label, count)
    st.caption("Le analizzate hanno almeno un controllo. Le escluse sono le analizzate che oggi non risultano consultabili.")
    for column, label, count in zip(
        st.columns(3), ("Acquisite", "Pubblicate nell’indice", "Pubblicazioni scadute"),
        (stats.acquired, stats.published, stats.expired),
    ):
        column.metric(label, count)
    st.caption("Le acquisite sono le offerte grezze. Le pubblicate sono le righe ancora presenti nell’indice, comprese le scadute.")
    for column, label, count in zip(
        st.columns(2), ("Fuori dall’indice", "Offerte con evidenze scadute"),
        (stats.acquired - stats.published, stats.expired_evidence),
    ):
        column.metric(label, count)
    st.caption("Le evidenze scadute sono contate se almeno l’ultimo esito di un controllo è oltre la sua validità.")
    for column, label, count in zip(
        st.columns(3), ("Nomi commerciali", "Confezioni AIC", "Venditori indicizzati"),
        (stats.medicines, stats.packages, stats.sellers),
    ):
        column.metric(label, count)
    coverage = f"{stats.covered_packages / stats.packages:.1%}" if stats.packages else "—"
    st.metric("Copertura confezioni", coverage)
    st.caption(f"{stats.covered_packages} confezioni con almeno un’offerta valida su {stats.packages}.")
    if stats.analyzed or stats.unverifiable:
        st.metric("Offerte non verificabili", stats.unverifiable)
        st.caption("Include offerte senza controlli e casi con esiti incerti o incompleti.")
    if stats.latest_check:
        st.text(f"Ultimo controllo registrato: {_date(stats.latest_check)}")
    if stats.latest_acquisition:
        st.text(f"Ultima acquisizione di un’offerta: {_date(stats.latest_acquisition)}")
    if updated := engine.latest_index_update():
        st.text(f"Ultima pubblicazione nell’indice: {_date(updated)}")
    if stats.reasons:
        st.subheader("Motivi osservabili delle esclusioni")
        st.bar_chart(
            [{"Motivo": reason, "Offerte": count} for reason, count in sorted(stats.reasons.items())],
            x="Motivo", y="Offerte", color="#00665D", horizontal=True,
        )
    if stats.outcomes:
        st.subheader("Esiti dei controlli")
        st.caption("Ultimo esito registrato per tipo di controllo e offerta, incluse le offerte fuori indice.")
        st.bar_chart(
            [{"Esito": _OUTCOME_LABELS[status], "Controlli": stats.outcomes[status]}
             for status in _OUTCOME_LABELS],
            x="Esito", y="Controlli", color="#00665D", horizontal=True,
        )
    if timings := st.session_state.get("search_latency_ms"):
        st.metric("Latenza mediana di ricerca", f"{median(timings):.1f} ms")
        st.caption(f"{len(timings)} letture nella sessione.")
    else:
        st.caption("La latenza viene misurata alla prima ricerca della sessione.")


def _home(engine: SearchEngine) -> None:
    for column, title, description in zip(
        st.columns(3), ("Medicinale", "Venditore", "Offerta"),
        ("Identità della confezione e vendibilità online.",
         "Autorizzazione e corrispondenza del dominio.",
         "Coerenza dei dati con la confezione selezionata."),
    ):
        with column:
            with st.container(border=True):
                st.markdown(f"**{title}**")
                st.caption(description)
    if examples := engine.examples():
        st.markdown("**Prova una ricerca**")
        for column, example in zip(st.columns(len(examples)), examples):
            column.button(example, key=f"example:{example}", on_click=_set_example, args=(example,))
    if updated := engine.latest_index_update():
        st.caption(f"Ultima pubblicazione nell’indice · {_date(updated)}")
    st.caption(
        "Fonti della demo · catalogo e registro sintetici locali." if engine.mode
        else "Fonti istituzionali · catalogo AIFA e registro dei venditori del Ministero della Salute."
    )


def _set_example(query: str) -> None:
    st.session_state["search_input"] = query
    _submit(query)


def _reset_search() -> None:
    for key in ("search_input", "submitted_query", "selected_aic", "open_seller_source"):
        st.session_state.pop(key, None)


class StreamlitSearch:
    def __init__(self, catalog: SearchEngine):
        self.catalog = catalog

    def render(self, search: SearchService) -> None:
        if query := st.session_state.get("submitted_query"):
            _search_results(self.catalog, search, query)
        elif "submitted_query" in st.session_state:
            st.info("Inserisci il nome del medicinale, il principio attivo o il codice AIC.")
        else:
            _home(self.catalog)


def main() -> None:
    st.set_page_config(page_title="PharmaSafe", page_icon="✚", layout="centered")
    st.markdown(f"<style>{_STYLESHEET.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
    st.markdown(
        '<div class="ps-masthead"><span class="ps-brand-icon" aria-hidden="true">✚</span>'
        '<strong>PharmaSafe</strong><span>Ricerca farmaceutica</span></div>',
        unsafe_allow_html=True,
    )
    page = st.radio(
        "Navigazione", ["Cerca", "Come funziona", "Index Monitor"],
        horizontal=True, label_visibility="collapsed",
    )
    mode = os.getenv("PHARMASAFE_MODE", "real")
    if mode not in {"demo", "real"}:
        st.error("Imposta PHARMASAFE_MODE su demo oppure real.")
        return
    default_path = "data/processed/demo.sqlite3" if mode == "demo" else "data/processed/pharmasafe.db"
    path = Path(os.getenv("PHARMASAFE_DB", default_path))
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    if mode == "demo":
        st.warning("DATI SIMULATI · Farmaci, venditori e controlli fittizi.")
    if page == "Come funziona":
        education.render()
        return
    if page == "Cerca":
        if "submitted_query" in st.session_state:
            st.button("Torna alla homepage", on_click=_reset_search)
        else:
            st.markdown(
                '<div class="pharmasafe-hero"><p class="ps-payoff">Safety first, price second.</p>'
                '<h1>La tua salute merita una ricerca sicura.</h1>'
                '<p>Cerca un medicinale e consulta le offerte che hanno superato '
                'i controlli documentali.</p></div>',
                unsafe_allow_html=True,
            )
        if "search_input" not in st.session_state:
            st.session_state["search_input"] = st.session_state.get("submitted_query", "")
        with st.form("search", border=False):
            field, action = st.columns([5, 1], vertical_alignment="center")
            query = field.text_input(
                "Cerca un medicinale", max_chars=160, label_visibility="collapsed", key="search_input",
                placeholder="Nome del medicinale, principio attivo o AIC",
            )
            if action.form_submit_button("Cerca", type="primary"):
                _submit(query)

    try:
        if not path.is_file():
            st.warning("Database assente. " + (
                "Esegui python -m scripts.seed_demo --extended." if mode == "demo"
                else "Configura il percorso del database popolato dalla pipeline offline."
            ))
            return
        # Un'unica fotografia SQLite per risultati, venditori, fonti e indicatori.
        with Database(path, read_only=True) as db:
            db.connection.execute("BEGIN")
            engine = SearchEngine(db, is_simulated=mode == "demo", now=utc_now())
            if mode == "real":
                count = db.connection.execute("SELECT count(*) FROM drugs WHERE catalog_active=1").fetchone()[0]
                st.caption(f"Catalogo reale · {count:,} confezioni".replace(",", "."))
            if page == "Index Monitor":
                _monitor(engine)
            else:
                StreamlitSearch(engine).render(engine)
    except (sqlite3.Error, ValueError, OSError):
        st.error("Database non disponibile o incompatibile con la modalità selezionata.")


if __name__ == "__main__":
    main()
