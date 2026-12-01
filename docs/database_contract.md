# PharmaSafe — contratto database v2

## Decisioni di compatibilità e migrazione (fase 2)

La fase 1 usa SQLite `user_version=1`. Prima dell'import reale si introduce v2:
nessuna tabella/colonna pubblica viene rinominata e FTS5 conserva le sei colonne
`aic, commercial_name, dosage, formulation, package, ingredients`.

Due assunzioni della v1 non descrivono i CSV ufficiali e richiedono un adeguamento:

1. `drug_ingredients` usa ora `id INTEGER PRIMARY KEY`. La coppia
   `(drug_aic, ingredient)` non è più globalmente univoca: ogni riga PA associata
   viene conservata separatamente con snapshot e numero di riga sorgente.
   L'API `upsert_ingredient(DrugIngredient)` resta disponibile per record manuali
   senza snapshot, con indice univoco parziale sulla vecchia coppia. Non usarla
   per importare gli snapshot: il loader usa INSERT batch con identità di riga.
2. `Drug.dosage`, `formulation` e `package` possono essere `None`. Gli input v1
   restano validi; i consumatori devono gestire i NULL dei dati reali. Non si
   riempiono i dosaggi ignoti con stringhe fittizie. Il modello non introduce
   campi extra obbligatori; le letture DB proiettano esplicitamente i campi del modello.

La migrazione v1→v2 ricostruisce solo drugs e drug_ingredients in transazione,
conserva righe commerciali e log, ricrea gli indici/trigger condivisi, controlla
le FK e revoca l'indice verificato (cambia il contratto del contesto). Non viene
eseguita automaticamente sul file demo: il builder lavora su una copia temporanea
del solo DB reale indicato. `Database.initialize()` migra il file che il chiamante
ha esplicitamente aperto. I vecchi client che scrivono direttamente con
`ON CONFLICT(drug_aic,ingredient)` devono passare all'API o alla chiave `id`;
le SELECT dei campi precedenti mantengono gli stessi nomi e tipi.

La fonte reale resta distinta dalla demo; nessun record PA non riconciliato crea
un Drug e nessun dato AIFA crea automaticamente un Seller o un'offerta.

## Schema effettivo

La definizione eseguibile è `src/schema.sql`. AIC e tutti i codici sorgente sono
TEXT; quantità PA sono TEXT nullable, senza conversioni numeriche distruttive.

- `drugs`: PK `aic TEXT` (9 cifre); campi pubblici v1 `commercial_name TEXT NOT NULL`,
  `dosage/formulation/package TEXT NULL`, `online_sale_allowed INTEGER NULL (0/1)`,
  `source_url/source_retrieved_at TEXT NOT NULL`, `is_simulated INTEGER (0/1)`.
  Estensioni: `normalized_name TEXT`, `dosage_text TEXT`, `dosage_value REAL`,
  `dosage_unit TEXT`, `pharmaceutical_form TEXT`, `package_size REAL`,
  `package_unit TEXT`, `parsing_status TEXT`, `parsing_notes TEXT` (JSON),
  `supply_regime_raw TEXT`, `supply_regime TEXT`, `administrative_status_raw TEXT`,
  `administrative_status TEXT`, `online_eligibility TEXT`, `source_snapshot_id TEXT`,
  `source_row INTEGER`, `catalog_active INTEGER`. Gli ultimi tre identificano la
  provenienza e la presenza nello snapshot corrente, senza cancellare riferimenti storici.
- `drug_ingredients`: PK `id INTEGER`; FK `drug_aic→drugs.aic`; campi v1
  `ingredient TEXT NOT NULL`, `strength TEXT NULL`; estensioni
  `ingredient_normalized TEXT`, `quantity TEXT NULL`, `unit TEXT NULL`,
  `source_snapshot_id TEXT NULL`, `source_row INTEGER NULL`.
  UNIQUE `(source_snapshot_id,source_row)`; UNIQUE parziale della vecchia coppia
  solo quando lo snapshot è NULL. Nessuna deduplicazione delle righe ufficiali.
- `aifa_snapshots`: PK `snapshot_id TEXT`, `download_manifest_json TEXT`,
  `imported_at TEXT`, `importer_version TEXT`, `code_hash TEXT`.
- `aifa_drugs_raw`: PK `(snapshot_id,source_row)`, `aic TEXT`, `raw_json TEXT`;
  FK snapshot. JSON conserva tutte le 15 colonne originali, anche spazi e vuoti.
- `aifa_pa_raw`: PK `(snapshot_id,source_row)`, `aic TEXT`, `ingredient TEXT`,
  `quantity TEXT NULL`, `unit TEXT NULL`, `matched INTEGER`, `raw_json TEXT`;
  FK snapshot. Conserva tutte le righe PA, anche quelle non associate. Nel JSON
  i campi originali rimangono inalterati; nelle colonne tipizzate i vuoti sono NULL.
- `aifa_build`: singleton PK `id=1`, `snapshot_id TEXT`, `built_at TEXT`,
  `importer_version TEXT`, `code_hash TEXT`, `summary_json TEXT`; metadati incorporati
  nel DB per evitare dipendenza esclusiva dal manifest esterno.
- `sellers`, `raw_offers`, `verification_log`, `verified_index`: colonne e FK v1
  invariate; log append-only. L'import non inserisce dati commerciali.
- `drugs_fts`: FTS5 con struttura/tokenizer v1, condiviso con Computer 2.

Date ISO-8601 UTC. Numero riga sorgente = posizione del record dati (1-based,
esclusa intestazione), non numero di linea fisica in presenza di campi multilinea.
Gli indici coprono AIC, nomi originali/normalizzati, ingredienti originali/normalizzati,
regime, ammissibilità, snapshot e righe PA non riconciliate.

Le FK di `drugs.source_snapshot_id`, `drug_ingredients.source_snapshot_id`,
`aifa_drugs_raw.snapshot_id`, `aifa_pa_raw.snapshot_id` e `aifa_build.snapshot_id`
puntano a `aifa_snapshots.snapshot_id`. Le tabelle raw conservano anche gli AIC
non riconciliati: il loro AIC non è una FK verso drugs.

### Tabelle commerciali invariate

Tutti i campi sotto sono NOT NULL salvo indicazione `NULL`; PK e CHECK rimangono
quelli del DDL condiviso. Gli import AIFA non producono righe in queste tabelle.

| Tabella | Colonne, tipi e chiavi |
| --- | --- |
| sellers | seller_id TEXT PK; name TEXT; domain TEXT; authorization_reference TEXT NULL; authorized INTEGER NULL (0/1); source_url TEXT; source_retrieved_at TEXT; is_simulated INTEGER (0/1) |
| raw_offers | offer_id TEXT PK; drug_aic TEXT FK→drugs.aic; seller_id TEXT FK→sellers.seller_id; url TEXT; title TEXT; price_cents INTEGER NULL (≥0); currency TEXT; available INTEGER NULL (0/1); captured_at TEXT; is_simulated INTEGER (0/1) |
| verification_log | id INTEGER PK; offer_id TEXT FK→raw_offers.offer_id; check_name TEXT (cinque controlli obbligatori); status TEXT (pass/fail/uncertain); subject_hash TEXT; evidence_reference TEXT; details TEXT; checked_at TEXT; valid_until TEXT; is_simulated INTEGER (0/1). Storico append-only. |
| verified_index | offer_id TEXT PK e FK→raw_offers.offer_id; subject_hash TEXT; verified_at TEXT; expires_at TEXT |

`Database.publish_offer()` resta l'unico punto di pubblicazione. V2 blocca anche
le confezioni con dosage/formulation/package NULL. `Database.read_verified_offers()`
mantiene la lettura difensiva locale degli esiti e delle scadenze.

## Regimi, stati e ammissibilità preliminare

Mapping per uguaglianza della descrizione completa, normalizzando solo spazi e
maiuscole/minuscole: `src/ingestion/normalization.py`. Nessun test per sottostringa.
Categorie: OTC, SOP, RR, RNR, RMR, RRL, RNRL, OSP, USPL, UNKNOWN. RMR corrisponde
alla descrizione sorgente della ricetta ministeriale a ricalco e alla sigla della
tabella AIFA; la pagina usa anche RMS per la categoria generale della prescrizione speciale.

Riferimenti consultati il 1 dicembre 2026:
[AIFA — regimi](https://www.aifa.gov.it/regime-di-fornitura-dei-farmaci) e
[Ministero — vendita online](https://www.salute.gov.it/new/it/tema/farmacie/autorizzazione-alla-vendita-line/).
Le categorie senza ricetta sono il prerequisito relativo al medicinale; venditore
e offerta richiedono verifiche distinte. La pagina ministeriale diretta presenta
una protezione browser; il contenuto è stato consultato tramite il risultato
indicizzato della stessa pagina istituzionale.

Stati amministrativi: `Autorizzata`, `Sospesa`, `UNKNOWN`.
Ammissibilità: `ELIGIBLE` solo per Autorizzata e OTC/SOP; `NOT_ELIGIBLE` per
Sospesa, regime con blocco esplicito o confezione non più nel catalogo corrente;
`UNKNOWN` negli altri casi. Il campo v1 `online_sale_allowed` proietta questi
stati rispettivamente in 1/0/NULL. È un prerequisito del medicinale, mai una
certificazione di venditore, disponibilità o offerta.

## Interfacce e query per Computer 2

`Database(path, read_only=True)`, `get_drug(aic)`, `list_drugs()` e
`read_verified_offers(aic)` mantengono l'accesso tramite modelli condivisi.
`list_drugs()` esclude confezioni archiviate; `get_drug()` permette letture storiche.
Per i nuovi campi si possono usare SELECT locali in sola lettura. Non convertire
gli AIC in interi; non assumere un solo ingrediente per AIC né una sola riga per
nome ingrediente. `dosage_value/unit` sono NULL per composizioni multiple o parsing
ambiguo. Il denominatore delle concentrazioni è incluso nell'unità, es. `mg/5 ml`.

```sql
SELECT * FROM drugs WHERE aic = '012745028';
SELECT aic, commercial_name, dosage, formulation, package, online_eligibility
FROM drugs WHERE catalog_active=1 AND normalized_name LIKE 'tachipirina%';
SELECT d.aic, d.commercial_name, i.ingredient, i.quantity, i.unit
FROM drug_ingredients i JOIN drugs d ON d.aic=i.drug_aic
WHERE d.catalog_active=1 AND i.ingredient_normalized='paracetamolo';
SELECT d.aic, d.commercial_name, d.dosage, d.package
FROM drugs_fts f JOIN drugs d ON d.aic=f.aic
WHERE drugs_fts MATCH 'tachipirina' AND d.catalog_active=1;
SELECT supply_regime, online_eligibility, count(*)
FROM drugs WHERE catalog_active=1 GROUP BY supply_regime, online_eligibility;
SELECT aic, ingredient, quantity, unit FROM aifa_pa_raw
WHERE matched=0 AND snapshot_id=(SELECT snapshot_id FROM aifa_build WHERE id=1);
```

Configurazione: `PHARMASAFE_DB=data/processed/pharmasafe.db`. Nessun secondo
Search Engine viene introdotto. Le query sul catalogo non autorizzano a mostrare
offerte grezze: usare esclusivamente `read_verified_offers()` per le offerte.

Computer 2 deve aggiornare i file condivisi v2 prima di aprire il nuovo database:
la vecchia implementazione v1 che valida `SELECT * FROM drugs` con `extra=forbid`
non accetta le colonne aggiuntive. Usare l'API aggiornata o proiezioni esplicite
dei campi del modello. Non è compatibilità binaria con il codice v1 non aggiornato.

API ingestion: `src.ingestion.aifa.load_sources(raw_dir)` valida e legge lo
snapshot; `import_sources(connection, sources, build_code_hash=..., built_at=...)`
esegue il batch transazionale solo sulla copia di staging;
`validate_database(connection, sources)` riconcilia righe, gruppi e integrità.
Il coordinatore pubblico è `scripts.build_database.build_database(...)`;
non invocare l'import direttamente su un database in uso.

## Ricostruzione e dati commerciali preesistenti

Il builder valida le sorgenti, clona il DB reale esistente tramite backup SQLite,
migra la copia, importa in transazione e pubblica con replace solo dopo i controlli.
Se snapshot e versione del codice coincidono, controlla il DB e non lo riscrive.
Un cambio snapshot revoca le pubblicazioni coinvolte; raw_offers, sellers e log
restano presenti. Medicinali usciti dallo snapshot sono conservati ma archiviati
e bloccati, per non spezzare le FK o dedurne un nuovo stato amministrativo.

Eseguire in finestra offline, con i writer commerciali fermi. Un lock del builder
impedisce due build contemporanee; il confronto del DB sorgente e dell'eventuale WAL
impedisce la pubblicazione se sono avvenute modifiche concorrenti durante la build.
Il replace del file richiede la riapertura delle connessioni dei lettori. DB e manifest
esterno sono file distinti: verificare sempre il suo hash; il DB contiene anche la
provenienza incorporata. Il database demo non viene sovrascritto o migrato dalla build.
