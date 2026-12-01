# PharmaSafe — database AIFA reale

Costruzione UTC: `2026-12-01T14:24:03.271529+00:00`. Verifica UTC: `2026-12-01T14:27:40.148977+00:00`. Snapshot: `20261201T133936832701Z_9e96019f`.

Percorso assoluto: `C:\Users\EMILIO\Documents\università\Hackaton 2\data\processed\pharmasafe.db`. Dimensione: **481353728 byte**. SHA-256: `4fcc95b67a4bca13ed5e4ca42b786da4184bbb0c784ffc174738e63aad0dff55`.

SQLite user_version **2**; importer `2.0.0`. Codice: `0de573d66b3899af504a0bf5ff690b3286a16ced40e7a6aed3b5e8bd70c4d760`. DB preesistente riutilizzato senza riscrittura: `True`.

## Verifica fisica e provenienza degli originali

I percorsi diretti data/raw/aifa/<nome>.csv non sono usati: la fase 1 salva gli originali immutabili in snapshots/<id>/. Sono state riutilizzate le copie valide indicate dal manifest, senza nuovi download o dati sintetici.

| File | Percorso assoluto | Byte | Modifica UTC | SHA-256 |
| --- | --- | --- | --- | --- |
| confezioni_fornitura | C:\Users\EMILIO\Documents\università\Hackaton 2\data\raw\aifa\snapshots\20261201T133936832701Z_9e96019f\confezioni_fornitura.csv | 82557487 | 2026-12-01T13:39:45.908283+00:00 | cc02b7abd3fea7b370cfa3e46fc852bf495538909db7d5225b7a8242edbca890 |
| PA_confezioni | C:\Users\EMILIO\Documents\università\Hackaton 2\data\raw\aifa\snapshots\20261201T133936832701Z_9e96019f\PA_confezioni.csv | 11609653 | 2026-12-01T13:39:48.965949+00:00 | 0bf6ce8fdba6722a65a2d00efe96ddc7af7e65b429244abee9c53c48951613bd |
| manifest | C:\Users\EMILIO\Documents\università\Hackaton 2\data\raw\aifa\manifest.json | 3184 | 2026-12-01T13:39:49.404819+00:00 | 5458d71425da29ea7991993e5c436610ea44f30207c51bb8e64cdb534e627666 |

Dimensioni e hash dei CSV corrispondono al manifest. Hash verificati nuovamente prima della pubblicazione del DB. I valori vengono letti come stringhe, preservando gli zeri degli AIC.

Confronto con profiling precedente: {"status": "all_compared_metrics_match", "path": "C:\\Users\\EMILIO\\Documents\\università\\Hackaton 2\\data\\processed\\aifa\\20261201T133936832701Z_9e96019f\\profile.json", "compared": {"drugs": 160119, "pa_rows": 340245, "pa_distinct_aic": 301515, "matched_pa_rows": 180486, "pa_only_aic": 141396, "duplicate_ingredient_groups_all_pa": 81}, "original_distributions_match": ["FORNITURA", "STATO_AMMINISTRATIVO"]}.

## Conteggi reali e controlli SQL

| Metrica | Risultato |
| --- | --- |
| drugs | 160119 |
| drug_aic_distinct | 160119 |
| pa_rows | 340245 |
| pa_distinct_aic | 301515 |
| matched_pa_rows | 180486 |
| unmatched_pa_rows | 159759 |
| common_aic | 160119 |
| pa_only_aic | 141396 |
| drugs_without_pa | 0 |
| duplicate_ingredient_groups_all_pa | 81 |
| duplicate_ingredient_excess_all_pa | 120 |
| exact_duplicate_drug_rows | 0 |
| exact_duplicate_pa_rows | 0 |
| raw_drugs | 160119 |
| pa_row_mismatches | 0 |
| ingredient_group_mismatches | 0 |
| archived_drugs | 0 |
| tachipirina_search_count | 58 |
| paracetamolo_search_aic_count | 558 |

Foreign key check: `[]`. Integrity check: `['ok']`. Tutte le righe PA associate sono confrontate per snapshot/numero riga, AIC, nome, quantità e unità; i conteggi per gruppo AIC/ingrediente coincidono con lo staging. FTS5 sottoposto a integrity-check.

Le righe PA senza match sono conservate in aifa_pa_raw con matched=0. Non generano medicinali, venditori o offerte; il loro stato amministrativo non viene dedotto.

## Distribuzione administrative_status_raw

| Valore | Record |
| --- | --- |
| Autorizzata | 160086 |
| Sospesa | 33 |

## Distribuzione administrative_status

| Valore | Record |
| --- | --- |
| Autorizzata | 160086 |
| Sospesa | 33 |

## Distribuzione supply_regime_raw

| Valore | Record |
| --- | --- |
| Medicinali non soggetti a prescrizione medica ma non da banco | 76063 |
| Medicinali soggetti a prescrizione medica | 55795 |
| Medicinali soggetti a prescrizione medica limitativa, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti | 7332 |
| Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente in ambiente ospedaliero o in una struttura ad esso assimilabile | 7296 |
| Medicinali soggetti a prescrizione medica limitativa, da rinnovare volta per volta, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti | 5632 |
| Medicinali soggetti a prescrizione medica da rinnovare volta per volta | 4933 |
| Medicinali non soggetti a prescrizione medica, da banco. | 2522 |
| Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente dallo specialista | 288 |
| Medicinali soggetti a prescrizione medica speciale con Ricetta Ministeriale a Ricalco | 251 |
| NULL | 5 |
| N.D. | 2 |

## Distribuzione supply_regime

| Valore | Record |
| --- | --- |
| SOP | 76063 |
| RR | 55795 |
| RRL | 7332 |
| OSP | 7296 |
| RNRL | 5632 |
| RNR | 4933 |
| OTC | 2522 |
| USPL | 288 |
| RMR | 251 |
| UNKNOWN | 7 |

## Distribuzione online_eligibility

| Valore | Record |
| --- | --- |
| NOT_ELIGIBLE | 81531 |
| ELIGIBLE | 78581 |
| UNKNOWN | 7 |

## Distribuzione parsing_status

| Valore | Record |
| --- | --- |
| PARTIAL | 89340 |
| PARSED | 57127 |
| MULTI_INGREDIENT | 13652 |

## Estrazione deterministica dei dati farmaceutici

Dosaggio scalare estratto: **69306 (43.28%)**. Non determinabile come singolo valore: **90813 (56.72%)**. È una misura di copertura delle regole, non una percentuale di accuratezza validata sull'intero dataset: manca un gold standard annotato. I test verificano esempi positivi, negativi e ambigui.

| Motivazione dosaggio | Record |
| --- | --- |
| no_unambiguous_mass_or_concentration | 6755 |
| parsed_literal_description | 69306 |
| multiple_ingredients_no_scalar_assignment | 13652 |
| ambiguous_multiple_doses_or_number_format | 3655 |
| unsupported_potency_not_a_mass_dose | 66751 |

Le concentrazioni conservano il denominatore nell'unità (es. mg/5 ml); non vengono convertite in dosi da somministrare. Il volume di confezione è separato. Per composizioni multiple e dosi ambigue gli scalari rimangono NULL; descrizione originale, candidati e motivazione restano disponibili. Il parsing di multipack non calcola totali per deduzione.

## Esempi reali richiesti, letti dal database

### AIC 012745028

| Campo | Valore |
| --- | --- |
| aic | 012745028 |
| commercial_name | TACHIPIRINA |
| dosage | 500 MG |
| formulation | Compressa |
| package | 500 MG COMPRESSE-10 COMPRESSE |
| dosage_value | 500.0 |
| dosage_unit | mg |
| pharmaceutical_form | compresse |
| package_size | 10.0 |
| package_unit | compresse |
| supply_regime_raw | Medicinali non soggetti a prescrizione medica ma non da banco |
| supply_regime | SOP |
| administrative_status | Autorizzata |
| online_eligibility | ELIGIBLE |

### AIC 012745143

| Campo | Valore |
| --- | --- |
| aic | 012745143 |
| commercial_name | TACHIPIRINA |
| dosage | 1000 MG |
| formulation | Compressa effervescente |
| package | 1000 MG COMPRESSE EFFERVESCENTI - 12 COMPRESSE |
| dosage_value | 1000.0 |
| dosage_unit | mg |
| pharmaceutical_form | compressa effervescente |
| package_size | 12.0 |
| package_unit | compresse |
| supply_regime_raw | Medicinali soggetti a prescrizione medica |
| supply_regime | RR |
| administrative_status | Autorizzata |
| online_eligibility | NOT_ELIGIBLE |

Ricerca FTS `tachipirina*`: **58 confezioni**. Ricerca esatta ingrediente normalizzato `paracetamolo`: **558 AIC distinti**.

## Regole di ammissibilità preliminare

Le categorie derivano dal dizionario di uguaglianza delle descrizioni complete, non da sottostringhe. ELIGIBLE richiede Autorizzata e OTC/SOP; Sospesa o regime con blocco esplicito produce NOT_ELIGIBLE; evidenze incomplete senza blocco producono UNKNOWN. Il bool legacy online_sale_allowed è la proiezione 1/0/NULL. Nessuna offerta viene pubblicata da questa classificazione.

| Descrizione originale riconosciuta | Categoria |
| --- | --- |
| Medicinali non soggetti a prescrizione medica, da banco. | OTC |
| Medicinali non soggetti a prescrizione medica ma non da banco | SOP |
| Medicinali soggetti a prescrizione medica | RR |
| Medicinali soggetti a prescrizione medica da rinnovare volta per volta | RNR |
| Medicinali soggetti a prescrizione medica speciale con Ricetta Ministeriale a Ricalco | RMR |
| Medicinali soggetti a prescrizione medica limitativa, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti | RRL |
| Medicinali soggetti a prescrizione medica limitativa, da rinnovare volta per volta, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti | RNRL |
| Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente in ambiente ospedaliero o in una struttura ad esso assimilabile | OSP |
| Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente dallo specialista | USPL |

Riferimenti istituzionali: [AIFA regimi](https://www.aifa.gov.it/regime-di-fornitura-dei-farmaci) e [Ministero vendita online](https://www.salute.gov.it/new/it/tema/farmacie/autorizzazione-alla-vendita-line/). Consultati il 1 dicembre 2026; per la pagina ministeriale protetta è stato consultato il risultato indicizzato della medesima pagina.

## Schema effettivo e compatibilità

Contratto e query: docs/database_contract.md. Nessun campo pubblico rinominato. drug_ingredients ha ora PK id; univocità di snapshot/riga e vecchia coppia limitata ai record manuali. dosage/formulation/package accettano NULL. Database proietta i campi dei modelli, senza passare le estensioni SQL a Pydantic. Indice drugs_fts invariato.

### drugs

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| aic | TEXT | 0 | 1 | NULL |
| commercial_name | TEXT | 1 | 0 | NULL |
| dosage | TEXT | 0 | 0 | NULL |
| formulation | TEXT | 0 | 0 | NULL |
| package | TEXT | 0 | 0 | NULL |
| online_sale_allowed | INTEGER | 0 | 0 | NULL |
| source_url | TEXT | 1 | 0 | NULL |
| source_retrieved_at | TEXT | 1 | 0 | NULL |
| is_simulated | INTEGER | 1 | 0 | NULL |
| normalized_name | TEXT | 0 | 0 | NULL |
| dosage_text | TEXT | 0 | 0 | NULL |
| dosage_value | REAL | 0 | 0 | NULL |
| dosage_unit | TEXT | 0 | 0 | NULL |
| pharmaceutical_form | TEXT | 0 | 0 | NULL |
| package_size | REAL | 0 | 0 | NULL |
| package_unit | TEXT | 0 | 0 | NULL |
| parsing_status | TEXT | 0 | 0 | NULL |
| parsing_notes | TEXT | 0 | 0 | NULL |
| supply_regime_raw | TEXT | 0 | 0 | NULL |
| supply_regime | TEXT | 1 | 0 | 'UNKNOWN' |
| administrative_status_raw | TEXT | 0 | 0 | NULL |
| administrative_status | TEXT | 1 | 0 | 'UNKNOWN' |
| online_eligibility | TEXT | 1 | 0 | 'UNKNOWN' |
| source_snapshot_id | TEXT | 0 | 0 | NULL |
| source_row | INTEGER | 0 | 0 | NULL |
| catalog_active | INTEGER | 1 | 0 | 1 |

### drug_ingredients

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| id | INTEGER | 0 | 1 | NULL |
| drug_aic | TEXT | 1 | 0 | NULL |
| ingredient | TEXT | 1 | 0 | NULL |
| strength | TEXT | 0 | 0 | NULL |
| ingredient_normalized | TEXT | 0 | 0 | NULL |
| quantity | TEXT | 0 | 0 | NULL |
| unit | TEXT | 0 | 0 | NULL |
| source_snapshot_id | TEXT | 0 | 0 | NULL |
| source_row | INTEGER | 0 | 0 | NULL |

### sellers

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| seller_id | TEXT | 0 | 1 | NULL |
| name | TEXT | 1 | 0 | NULL |
| domain | TEXT | 1 | 0 | NULL |
| authorization_reference | TEXT | 0 | 0 | NULL |
| authorized | INTEGER | 0 | 0 | NULL |
| source_url | TEXT | 1 | 0 | NULL |
| source_retrieved_at | TEXT | 1 | 0 | NULL |
| is_simulated | INTEGER | 1 | 0 | NULL |

### raw_offers

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| offer_id | TEXT | 0 | 1 | NULL |
| drug_aic | TEXT | 1 | 0 | NULL |
| seller_id | TEXT | 1 | 0 | NULL |
| url | TEXT | 1 | 0 | NULL |
| title | TEXT | 1 | 0 | NULL |
| price_cents | INTEGER | 0 | 0 | NULL |
| currency | TEXT | 1 | 0 | NULL |
| available | INTEGER | 0 | 0 | NULL |
| captured_at | TEXT | 1 | 0 | NULL |
| is_simulated | INTEGER | 1 | 0 | NULL |

### verification_log

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| id | INTEGER | 0 | 1 | NULL |
| offer_id | TEXT | 1 | 0 | NULL |
| check_name | TEXT | 1 | 0 | NULL |
| status | TEXT | 1 | 0 | NULL |
| subject_hash | TEXT | 1 | 0 | NULL |
| evidence_reference | TEXT | 1 | 0 | NULL |
| details | TEXT | 1 | 0 | NULL |
| checked_at | TEXT | 1 | 0 | NULL |
| valid_until | TEXT | 1 | 0 | NULL |
| is_simulated | INTEGER | 1 | 0 | NULL |

### verified_index

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| offer_id | TEXT | 0 | 1 | NULL |
| subject_hash | TEXT | 1 | 0 | NULL |
| verified_at | TEXT | 1 | 0 | NULL |
| expires_at | TEXT | 1 | 0 | NULL |

### aifa_snapshots

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| snapshot_id | TEXT | 0 | 1 | NULL |
| download_manifest_json | TEXT | 1 | 0 | NULL |
| imported_at | TEXT | 1 | 0 | NULL |
| importer_version | TEXT | 1 | 0 | NULL |
| code_hash | TEXT | 1 | 0 | NULL |

### aifa_drugs_raw

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| snapshot_id | TEXT | 1 | 1 | NULL |
| source_row | INTEGER | 1 | 2 | NULL |
| aic | TEXT | 1 | 0 | NULL |
| raw_json | TEXT | 1 | 0 | NULL |

### aifa_pa_raw

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| snapshot_id | TEXT | 1 | 1 | NULL |
| source_row | INTEGER | 1 | 2 | NULL |
| aic | TEXT | 1 | 0 | NULL |
| ingredient | TEXT | 0 | 0 | NULL |
| quantity | TEXT | 0 | 0 | NULL |
| unit | TEXT | 0 | 0 | NULL |
| matched | INTEGER | 1 | 0 | NULL |
| raw_json | TEXT | 1 | 0 | NULL |

### aifa_build

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| id | INTEGER | 0 | 1 | NULL |
| snapshot_id | TEXT | 1 | 0 | NULL |
| built_at | TEXT | 1 | 0 | NULL |
| importer_version | TEXT | 1 | 0 | NULL |
| code_hash | TEXT | 1 | 0 | NULL |
| summary_json | TEXT | 1 | 0 | NULL |

### drugs_fts

| Colonna | Tipo | NOT NULL | PK | Default |
| --- | --- | --- | --- | --- |
| aic |  | 0 | 0 | NULL |
| commercial_name |  | 0 | 0 | NULL |
| dosage |  | 0 | 0 | NULL |
| formulation |  | 0 | 0 | NULL |
| package |  | 0 | 0 | NULL |
| ingredients |  | 0 | 0 | NULL |

## Riproducibilità, transazioni e dati commerciali

L'import avviene in transazione con inserimenti batch. File temporaneo controllato prima del replace; snapshot/codice identici riutilizzano il file senza modificarne l'hash. In presenza di un DB reale si clona il contenuto SQLite e si conserva una copia di backup prima della migrazione; righe sellers/raw_offers/verification_log non sono cancellate. Un nuovo catalogo revoca le pubblicazioni pregresse. Confezioni assenti vengono archiviate e bloccate, non eliminate.

Tabelle commerciali: {"sellers": 0, "raw_offers": 0, "verification_log": 0, "verified_index": 0}. Backup precedente: None.

## Test

{
  "status": "passed",
  "tests": 118,
  "failures": 0,
  "errors": 0,
  "skipped": 0,
  "passed": 118,
  "path": "C:\\Users\\EMILIO\\Documents\\università\\Hackaton 2\\data\\processed\\aifa_tests.xml",
  "sha256": "b7ad9abe3af34df07a7bfb4581da82e1218883508d0f86c17b2e7966a8b300a0",
  "suite_timestamps": [
    "2026-12-01T15:23:35.251901+01:00"
  ]
}

## Criticità e limiti

- I valori derivati NULL sono intenzionali: il parser non copre tutte le formulazioni e non sostituisce le evidenze ufficiali. Nessuna misura di accuratezza globale viene inventata.

- L'anagrafica amministrativa non attesta disponibilità commerciale o autorizzazione di venditori; il DB reale non contiene offerte inventate.

- I client SQL che assumevano unicità della coppia AIC/ingrediente devono usare id o l'API manuale compatibile; i consumer devono gestire i campi nullable. La migrazione è documentata e il DB demo non è modificato.

- Eseguire la build con writer commerciali fermi. Lock e confronto del DB/WAL rilevano modifiche durante l'import; la sostituzione del file richiede riapertura delle connessioni. Manifest esterno e DB sono file distinti: controllare l'hash; provenienza e versione sono anche incorporate nel DB.

- Gli originali rimangono nelle sottocartelle dello snapshot, non nei percorsi diretti richiesti come esempio. Le 19 colonne originali sono preservate integralmente nei JSON raw, inclusi spazi e vuoti; nelle colonne tipizzate i mancanti sono NULL.
