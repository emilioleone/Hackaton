"""Spiegazione del flusso e riferimenti istituzionali consultabili dal lettore."""

import streamlit as st


def render() -> None:
    st.header("Come funziona PharmaSafe")
    st.markdown(
        "Una farmacia autorizzata è solo una parte del controllo. Serve identificare "
        "la confezione, verificarne la vendibilità online e stabilire che i dati "
        "della singola offerta corrispondano alla confezione."
    )
    st.subheader("Medicinale e codice AIC")
    st.markdown(
        "AIC significa Autorizzazione all’Immissione in Commercio. Il codice "
        "permette di distinguere una confezione dalle altre dello stesso medicinale. "
        "L’AIFA cura le autorizzazioni nazionali e le informazioni sui medicinali. "
        "L’autorizzazione all’immissione in commercio e la vendibilità online sono "
        "condizioni distinte. La vendita online al pubblico riguarda i medicinali "
        "senza obbligo di prescrizione, tramite soggetti autorizzati. "
        "[Autorizzazione dei farmaci · AIFA](https://www.aifa.gov.it/it/web/guest/autorizzazione-dei-farmaci) · "
        "[Vendita online · Ministero della Salute](https://www.salute.gov.it/new/it/tema/farmacie/autorizzazione-alla-vendita-line/)"
    )
    st.subheader("Venditore e logo ministeriale")
    st.markdown(
        "Il Ministero della Salute pubblica l’elenco dei soggetti autorizzati. "
        "Il logo previsto per la vendita online rimanda alla voce del venditore "
        "in quell’elenco, dove si può riscontrare il sito registrato. "
        "[Logo identificativo nazionale · Ministero della Salute](https://www.salute.gov.it/new/it/tema/farmacie/logo-comune-e-sito-web-la-vendita-line/)"
    )
    st.subheader("Offerta ed evidenze")
    st.markdown(
        "PharmaSafe mostra le offerte pubblicate con tutti i controlli documentali "
        "obbligatori validi al momento della lettura. Dati mancanti, esiti incerti e "
        "scadenze possono lasciare un’offerta fuori dai risultati. I controlli "
        "riguardano documenti e dati registrati. L’autenticità fisica del prodotto "
        "richiede accertamenti diversi."
    )
