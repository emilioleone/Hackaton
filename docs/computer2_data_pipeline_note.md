# Nota tecnica per Computer 2

DB reale: `C:\Users\EMILIO\Documents\università\Hackaton 2\data\processed\pharmasafe.db` (481353728 byte). SHA-256 `4fcc95b67a4bca13ed5e4ca42b786da4184bbb0c784ffc174738e63aad0dff55`.

Impostare `PHARMASAFE_DB=data/processed/pharmasafe.db` e aprire in sola lettura. Schema SQLite v2; dettagli, FK, tipi e query in `docs/database_contract.md`. Le sei tabelle condivise e le sei colonne FTS5 mantengono i nomi precedenti.

Cambiamenti: PK `drug_ingredients.id` per preservare righe PA distinte; `dosage/formulation/package` nullable; estensioni normalizzate e staging con provenienza. Gestire NULL e relazioni 1:N; non deduplicare per nome ingrediente.

Accesso: `Database.get_drug`, `list_drugs`, `read_verified_offers`; per campi aggiuntivi usare SQL documentato. Ricerca su AIC TEXT, commercial_name, normalized_name, ingredient, ingredient_normalized, dosage/formulation/package e FTS5. Filtrare catalog_active=1.

Regimi: OTC, SOP, RR, RNR, RMR, RRL, RNRL, OSP, USPL, UNKNOWN. Stati: Autorizzata, Sospesa, UNKNOWN. Ammissibilità: ELIGIBLE, NOT_ELIGIBLE, UNKNOWN. Il bool online_sale_allowed è un prerequisito del medicinale, mai una verifica di venditore/offerta.

Confezioni attive 160119; righe ingredienti associate 180486; PA non riconciliati 159759. Tabelle commerciali: {"sellers": 0, "raw_offers": 0, "verification_log": 0, "verified_index": 0}.

Il file demo rimane separato. Parsing conservativo: scalari NULL per ambiguità/composizioni multiple; riaprire le connessioni dopo una ricostruzione offline. Nessun Search Engine/frontend aggiuntivo implementato.
