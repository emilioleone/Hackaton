"""UI minimale locale: il motore query sarà sviluppato nel modulo search."""

import os
from pathlib import Path

import streamlit as st

from src.database import Database


def main() -> None:
    st.set_page_config(page_title="PharmaSafe", page_icon="💊")
    st.title("PharmaSafe")
    st.caption("Farmaci Online Sicuri – Il clic giusto")
    st.info("Prototipo informativo: seleziona una confezione dal catalogo locale. "
            "L'interpretazione delle query sarà implementata nel modulo search.")
    path = Path(os.getenv("PHARMASAFE_DB", "data/processed/demo.sqlite3"))
    if not path.is_file():
        st.warning("Database assente. Esegui: python -m scripts.seed_demo")
        return
    # La UI apre SQLite in sola lettura: non inizializza, verifica o pubblica dati.
    with Database(path, read_only=True) as db:
        drugs = db.list_drugs()
        if not drugs:
            st.info("Catalogo vuoto: eseguire la pipeline offline.")
            return
        if any(d.is_simulated for d in drugs):
            st.warning("DATI SIMULATI — farmaci, venditori e controlli inventati. "
                       "Nessuna autorizzazione reale attestata.")
        selected = st.selectbox(
            "Confezione", drugs, index=None, placeholder="Seleziona una confezione",
            format_func=lambda d: f"{d.commercial_name} · {d.dosage} · {d.formulation} · {d.package} · AIC {d.aic}",
        )
        if selected is None:
            return
        offers = db.read_verified_offers(selected.aic)
        st.caption(f"Fonte catalogo: {selected.source_url} · acquisita {selected.source_retrieved_at.isoformat()}")
        if not offers:
            st.info("Nessuna offerta pubblicata con tutti i controlli validi.")
        for result in offers:
            offer = result.offer
            st.subheader(offer.title)
            st.write(f"€ {offer.price_cents / 100:.2f} · venditore: {offer.seller_id}")
            st.caption(f"Pubblicata {result.verified_at.isoformat()} · scade {result.expires_at.isoformat()}")
            if offer.is_simulated:
                st.code(offer.url)  # nessun collegamento attivo verso un venditore fittizio
            else:
                st.link_button("Vai al venditore", offer.url)


if __name__ == "__main__":
    main()
