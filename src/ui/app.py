"""Interfaccia locale per la ricerca informativa nel catalogo PharmaSafe."""

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

import streamlit as st

from src.database import Database, utc_now
from src.models import CheckName, Drug, VerifiedOffer
from src.search.engine import SearchEngine, SearchState, search_state

_CHECK_LABELS = {
    CheckName.SELLER_AUTHORIZATION: "Autorizzazione del venditore",
    CheckName.DOMAIN_MATCH: "Corrispondenza del dominio",
    CheckName.DRUG_IDENTITY: "Identità del medicinale",
    CheckName.ONLINE_SALE_ELIGIBILITY: "Idoneità alla vendita online",
    CheckName.OFFER_CONSISTENCY: "Coerenza dell’offerta",
}


def _package(drug: Drug) -> str:
    return f"{drug.dosage} · {drug.formulation} · {drug.package} · AIC {drug.aic}"


def _offer(engine: SearchEngine, result: VerifiedOffer, *, detail: bool = False) -> None:
    offer = result.offer
    seller = engine.seller(offer.seller_id)
    checks = engine.evidence(offer.drug_aic, offer.offer_id)
    euros, cents = divmod(offer.price_cents, 100)
    with st.container(border=True):
        st.subheader(offer.title)
        st.write(f"**{euros},{cents:02d} €** · {seller.name}")
        st.success("Controlli documentali superati" + (" · Simulazione" if offer.is_simulated else ""))
        st.text(f"{seller.domain} · AIC {offer.drug_aic}")
        st.caption(
            f"Pubblicata il {result.verified_at:%d/%m/%Y %H:%M} UTC · "
            f"Valida fino al {result.expires_at:%d/%m/%Y %H:%M} UTC"
        )
        if checks:
            last_check = max(check.checked_at for check in checks)
            st.caption(f"Ultimo controllo registrato il {last_check:%d/%m/%Y %H:%M} UTC")
        st.text(f"Fonte venditore: {seller.source_url}")
        if detail:
            st.markdown("**Evidenze e fonti documentali**")
            st.text(f"Riferimento documentale: {seller.authorization_reference}")
            for check in checks:
                st.markdown(f"**{_CHECK_LABELS[check.check_name]}**")
                st.caption(f"Esito registrato · {check.status.value}")
                st.text(check.details)
                st.text(check.evidence_reference)
                st.caption(
                    f"Controllato il {check.checked_at:%d/%m/%Y %H:%M} UTC · "
                    f"Valido fino al {check.valid_until:%d/%m/%Y %H:%M} UTC"
                )
        else:
            st.button(
                "Evidenze e fonti documentali", key=f"evidence:{offer.offer_id}",
                on_click=_set_detail, args=(offer.offer_id,),
            )


def _set_detail(offer_id: str | None) -> None:
    st.session_state["detail_offer_id"] = offer_id


def _submit(query: str) -> None:
    st.session_state["submitted_query"] = query.strip()
    _select_package(None)


def _select_package(aic: str | None) -> None:
    st.session_state["selected_aic"] = aic
    _set_detail(None)


def _search_results(engine: SearchEngine, query: str) -> None:
    start = perf_counter()
    result = engine.search(query, selected_aic=st.session_state.get("selected_aic"))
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
        for drug in result.candidates:
            with st.container(border=True):
                st.markdown(f"**{drug.commercial_name}**")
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
    with st.container(border=True):
        st.header(drug.commercial_name)
        st.text(_package(drug))
        ingredients = ", ".join(engine.ingredients(drug.aic))
        if ingredients:
            st.text(f"Principi attivi: {ingredients}")
        st.text(f"Fonte catalogo: {drug.source_url}")
        st.caption(f"Acquisita il {drug.source_retrieved_at:%d/%m/%Y %H:%M} UTC")
    if state == SearchState.NOT_ELIGIBLE:
        st.error("Vendita online non ammessa per questa confezione. Per informazioni rivolgiti al medico o al farmacista.")
    elif state == SearchState.ELIGIBILITY_UNKNOWN:
        st.warning("Informazioni insufficienti per stabilire se la vendita online è ammessa.")
    elif state == SearchState.NO_VERIFIED_OFFERS:
        st.info("Nessuna offerta pubblicata con tutti i controlli validi per questa confezione. Il dato riguarda l’indice PharmaSafe.")
    else:
        detail_id = st.session_state.get("detail_offer_id")
        if detail_id:
            st.button("Torna alle offerte", on_click=_set_detail, args=(None,))
            selected = next((offer for offer in result.offers if offer.offer.offer_id == detail_id), None)
            if selected is None:
                st.info("L’offerta selezionata non è più consultabile.")
            else:
                _offer(engine, selected, detail=True)
        else:
            for offer in result.offers:
                _offer(engine, offer)


def _date(value: str) -> str:
    return f"{datetime.fromisoformat(value):%d/%m/%Y %H:%M} UTC"


def _monitor(engine: SearchEngine) -> None:
    st.header("Index Monitor")
    stats = engine.index_stats()
    for column, label, count in zip(
        st.columns(3), ("Analizzate", "Verificate", "Escluse"), (stats.analyzed, stats.admitted, stats.excluded)
    ):
        column.metric(label, count)
    st.caption("Le analizzate hanno almeno un controllo. Le escluse sono le analizzate fuori dall’indice consultabile.")
    for column, label, count in zip(
        st.columns(3), ("Nomi commerciali", "Confezioni AIC", "Venditori indicizzati"),
        (stats.medicines, stats.packages, stats.sellers),
    ):
        column.metric(label, count)
    coverage = stats.covered_packages / stats.packages if stats.packages else 0
    st.metric("Copertura confezioni", f"{coverage:.1%}")
    st.caption(f"{stats.covered_packages} confezioni con almeno un’offerta valida su {stats.packages}.")
    if stats.analyzed or stats.unverifiable:
        st.metric("Offerte non verificabili", stats.unverifiable)
        st.caption("Include offerte senza controlli e casi con esiti incerti o incompleti.")
    if stats.latest_check:
        st.text(f"Ultimo controllo registrato: {_date(stats.latest_check)}")
    if updated := engine.latest_index_update():
        st.text(f"Ultima pubblicazione nell’indice: {_date(updated)}")
    if stats.reasons:
        st.subheader("Motivi osservabili delle esclusioni")
        st.bar_chart(
            [{"Motivo": reason, "Offerte": count} for reason, count in sorted(stats.reasons.items())],
            x="Motivo", y="Offerte", color="#00665D", horizontal=True,
        )
    if timings := st.session_state.get("search_latency_ms"):
        st.metric("Latenza mediana di ricerca", f"{median(timings):.1f} ms")
        st.caption(f"{len(timings)} letture nella sessione.")
    else:
        st.caption("La latenza viene misurata alla prima ricerca della sessione.")


def _home(engine: SearchEngine) -> None:
    st.markdown("Cerca una confezione e consulta le offerte con controlli documentali validi.")
    for example in engine.examples():
        st.button(example, key=f"example:{example}", on_click=_set_example, args=(example,))
    if updated := engine.latest_index_update():
        st.caption(f"Ultima pubblicazione nell’indice · {_date(updated)}")
    st.caption(
        "Fonti della demo · catalogo e registro sintetici locali." if engine.mode
        else "Fonti istituzionali · catalogo AIFA e registro dei venditori del Ministero della Salute."
    )


def _set_example(query: str) -> None:
    st.session_state["search_input"] = query
    _submit(query)


def main() -> None:
    st.set_page_config(page_title="PharmaSafe", page_icon="✚", layout="centered")
    st.markdown(
        """
        <style>
        .pharmasafe-hero { text-align: center; padding: clamp(2rem, 8vh, 5rem) 0 1.5rem; }
        .pharmasafe-hero h1 {
          color: #00665D; font-size: clamp(2.4rem, 9vw, 4.4rem);
          letter-spacing: -.065em; padding: 0; line-height: 1.1;
        }
        .pharmasafe-hero p { color: #476761; margin: .7rem 0 0; }
        [data-testid="stTextInput"] input { border-radius: 2rem; padding: .8rem 1rem; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 1rem; }
        [data-testid="stCodeBlock"] pre, [data-testid="stText"] {
          white-space: pre-wrap; overflow-wrap: anywhere;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    page = st.radio("Navigazione", ["Cerca", "Index Monitor"], horizontal=True, label_visibility="collapsed")
    mode = os.getenv("PHARMASAFE_MODE", "demo")
    if mode not in {"demo", "real"}:
        st.error("Imposta PHARMASAFE_MODE su demo oppure real.")
        return
    default_path = f"data/processed/{'demo' if mode == 'demo' else 'pharmasafe'}.sqlite3"
    path = Path(os.getenv("PHARMASAFE_DB", default_path))
    if mode == "demo":
        st.warning("DATI SIMULATI · Farmaci, venditori e controlli fittizi.")
    if page == "Cerca":
        st.markdown(
            '<div class="pharmasafe-hero"><h1>✚ PharmaSafe</h1>'
            '<p>Safety first, price second</p></div>',
            unsafe_allow_html=True,
        )
        with st.form("search", border=False):
            query = st.text_input(
                "Cerca un medicinale", max_chars=160, label_visibility="collapsed", key="search_input",
                placeholder="Nome del medicinale, principio attivo o AIC",
            )
            if st.form_submit_button("Cerca", type="primary"):
                _submit(query)

    if not path.is_file():
        st.warning("Database assente. " + (
            "Esegui python -m scripts.seed_demo." if mode == "demo"
            else "Configura il percorso del database popolato dalla pipeline offline."
        ))
        return

    try:
        # Un'unica fotografia SQLite per risultati, venditori, fonti e indicatori.
        with Database(path, read_only=True) as db:
            db.connection.execute("BEGIN")
            engine = SearchEngine(db, is_simulated=mode == "demo", now=utc_now())
            if page == "Index Monitor":
                _monitor(engine)
            elif st.session_state.get("submitted_query"):
                _search_results(engine, st.session_state["submitted_query"])
            elif "submitted_query" in st.session_state:
                st.info("Inserisci il nome del medicinale, il principio attivo o il codice AIC.")
            else:
                _home(engine)
    except (sqlite3.Error, ValueError):
        st.error("Database non disponibile o incompatibile con la modalità selezionata.")


if __name__ == "__main__":
    main()
