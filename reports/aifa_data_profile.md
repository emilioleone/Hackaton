# PharmaSafe — profilo reale dei dati AIFA

Generato 2026-12-01T13:48:26.982376+00:00 (UTC). Snapshot `20261201T133936832701Z_9e96019f`. **Dati ufficiali, non sintetici.**

Fonte istituzionale: [Liste dei farmaci AIFA](https://www.aifa.gov.it/liste-dei-farmaci). La sezione Anagrafica presenta i dati come provvisori e descrittivi; la data di acquisizione non prova la data di efficacia dei singoli record.

Analisi esclusivamente esplorativa: nessuna importazione in SQLite, nessuna classificazione di vendibilità online, nessun accesso a farmacie o stampati FI/RCP.

## Metodo e riproducibilità

Originali immutabili sotto `data/raw/aifa/snapshots/`, manifest atomico `data/raw/aifa/manifest.json`. Integrità SHA-256 e dimensione verificate prima dell'analisi. Tutte le colonne lette da Pandas come stringhe, con inferenza NA disabilitata. Gli AIC non sono convertiti in numeri né completati con zeri inventati.

Mancante = stringa vuota o composta soltanto da spazi. Token testuali come `N.D.` e `Non nota` sono conteggiati separatamente e non interpretati normativamente. Distinti e duplicati sono calcolati sui valori originali; trim/casefold si applicano soltanto ai filtri esplorativi.

Risultati completi locali: `data/processed/aifa/20261201T133936832701Z_9e96019f`. `profile.json` contiene statistiche e provenienza; `value_counts/<dataset>/<colonna>.csv` contiene tutti i valori distinti e frequenze, inclusi vuoti. `tachipirina_all.csv`, `paracetamolo_all.csv`, `ingredient_key_collisions.csv` conservano gli estratti reali. CSV originali ed elaborati sono esclusi da Git.

## Descrizione e dimensioni dei file

| File | Byte originali | Righe dati | Colonne | Delimitatore |
| --- | --- | --- | --- | --- |
| confezioni_fornitura.csv | 82557487 | 160119 | 15 | ';' |
| PA_confezioni.csv | 11609653 | 340245 | 4 | ';' |

### confezioni_fornitura.csv

URL: [confezioni_fornitura.csv](https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv). Download UTC: `2026-12-01T13:39:47.777669+00:00`. Content-Type: `text/csv`; Last-Modified HTTP: `Tue, 01 Dec 2026 00:02:04 GMT` (metadato del server, non data di aggiornamento di ciascun record).

SHA-256: `cc02b7abd3fea7b370cfa3e46fc852bf495538909db7d5225b7a8242edbca890`. File: `snapshots/20261201T133936832701Z_9e96019f/confezioni_fornitura.csv` rispetto a `data/raw/aifa/`.

Decodifica utilizzata: `utf-8-sig`. BOM UTF-8: `False`. Solo byte ASCII: encoding originale non univocamente determinabile. Codifiche provate compatibili: utf-8-sig, cp1252, iso-8859-1.

Nomi esatti delle colonne e qualità:

| Colonna | Mancanti | Distinti non vuoti | Valori con spazi esterni | Chiave singola candidata |
| --- | --- | --- | --- | --- |
| CODICE_AIC | 0 | 160119 | 0 | True |
| COD_FARMACO | 0 | 12657 | 0 | False |
| COD_CONFEZIONE | 0 | 990 | 0 | False |
| DENOMINAZIONE | 0 | 10543 | 4 | False |
| DESCRIZIONE | 0 | 67249 | 6990 | False |
| CODICE_DITTA | 0 | 867 | 0 | False |
| RAGIONE_SOCIALE | 0 | 867 | 0 | False |
| STATO_AMMINISTRATIVO | 0 | 2 | 0 | False |
| TIPO_PROCEDURA | 1 | 7 | 0 | False |
| FORMA | 0 | 295 | 50 | False |
| CODICE_ATC | 0 | 2277 | 0 | False |
| PA_ASSOCIATI | 0 | 3954 | 0 | False |
| FORNITURA | 5 | 10 | 0 | False |
| LINK_FI | 0 | 12657 | 0 | False |
| LINK_RCP | 0 | 12657 | 0 | False |

Duplicati esatti oltre la prima occorrenza: **0**. AIC non conformi a 9 cifre: **0**; righe con AIC che inizia per zero: **160119**.

Token osservati (distinti dai campi vuoti): {"FORMA": {"Non nota": 10722}, "PA_ASSOCIATI": {"N.D.": 20836}, "FORNITURA": {"N.D.": 2}}.

### PA_confezioni.csv

URL: [PA_confezioni.csv](https://drive.aifa.gov.it/farmaci/PA_confezioni.csv). Download UTC: `2026-12-01T13:39:49.377496+00:00`. Content-Type: `text/csv`; Last-Modified HTTP: `Tue, 01 Dec 2026 00:02:04 GMT` (metadato del server, non data di aggiornamento di ciascun record).

SHA-256: `0bf6ce8fdba6722a65a2d00efe96ddc7af7e65b429244abee9c53c48951613bd`. File: `snapshots/20261201T133936832701Z_9e96019f/PA_confezioni.csv` rispetto a `data/raw/aifa/`.

Decodifica utilizzata: `utf-8-sig`. BOM UTF-8: `False`. Solo byte ASCII: encoding originale non univocamente determinabile. Codifiche provate compatibili: utf-8-sig, cp1252, iso-8859-1.

Nomi esatti delle colonne e qualità:

| Colonna | Mancanti | Distinti non vuoti | Valori con spazi esterni | Chiave singola candidata |
| --- | --- | --- | --- | --- |
| CODICE_AIC | 0 | 301515 | 0 | False |
| PRINCIPIO_ATTIVO | 0 | 5773 | 518 | False |
| QUANTITA | 160310 | 1974 | 56995 | False |
| UNITA_MISURA | 136884 | 94 | 204 | False |

Duplicati esatti oltre la prima occorrenza: **0**. AIC non conformi a 9 cifre: **0**; righe con AIC che inizia per zero: **340245**.

Token osservati (distinti dai campi vuoti): {"PRINCIPIO_ATTIVO": {"N.D.": 52904}, "UNITA_MISURA": {"N.D.": 81474}}.

## Regimi di fornitura e stati amministrativi

Valori letterali completi presenti nello snapshot, senza ricodifiche in sigle o conclusioni sulla vendita online. Frequenze riferite alle righe dell'anagrafica, non al numero di marchi.

### FORNITURA

| Valore originale | Frequenza |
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
| (vuoto) | 5 |
| N.D. | 2 |

### STATO_AMMINISTRATIVO

| Valore originale | Frequenza |
| --- | --- |
| Autorizzata | 160086 |
| Sospesa | 33 |

## Chiavi e relazione tra i dataset

Colonne comuni esatte: `CODICE_AIC`. Join proposto: **`CODICE_AIC` = `CODICE_AIC`**, senza conversione numerica.

| Verifica | Valore |
| --- | --- |
| join_key | CODICE_AIC |
| left_distinct_keys | 160119 |
| right_distinct_keys | 301515 |
| common_distinct_keys | 160119 |
| left_only_distinct_keys | 0 |
| right_only_distinct_keys | 141396 |
| right_matched_rows | 180486 |
| right_unmatched_rows | 159759 |
| inner_join_rows | 180486 |
| cardinality_on_common_keys | 1:N |
| max_right_rows_per_common_key | 30 |
| left_key_unique | True |
| right_key_unique | False |
| aic_equals_drug_plus_package_rows | 160119 |
| ingredient_pair_duplicate_groups | 81 |
| ingredient_pair_collision_rows_in_anagrafica | 179 |

Chiavi testate (la candidatura richiede unicità e assenza di vuoti):

| Dataset | Colonne | Righe chiave mancante | Duplicati oltre il primo | Righe in gruppi duplicati | Candidata |
| --- | --- | --- | --- | --- | --- |
| confezioni_fornitura | CODICE_AIC | 0 | 0 | 0 | True |
| confezioni_fornitura | COD_FARMACO + COD_CONFEZIONE | 0 | 0 | 0 | True |
| PA_confezioni | CODICE_AIC | 0 | 38730 | 63430 | False |
| PA_confezioni | CODICE_AIC + PRINCIPIO_ATTIVO | 0 | 120 | 201 | False |
| PA_confezioni | CODICE_AIC + PRINCIPIO_ATTIVO + QUANTITA + UNITA_MISURA | 168419 | 0 | 0 | False |

Combinazioni minime candidate senza valori mancanti nel PA: []. Una combinazione univoca osservata non è una garanzia di chiave stabile della fonte.

Cardinalità sul dominio comune: **1:N** da confezioni a righe PA. I **141396 AIC** presenti soltanto nel PA non hanno nome/stato nell'anagrafica scaricata: non vengono classificati come revocati, sospesi o commercializzati per deduzione.

| Righe PA per confezione comune | Numero confezioni |
| --- | --- |
| 1 | 146796 |
| 2 | 10995 |
| 3 | 1008 |
| 4 | 504 |
| 5 | 263 |
| 6 | 157 |
| 7 | 154 |
| 8 | 78 |
| 9 | 31 |
| 10 | 34 |
| 11 | 17 |
| 12 | 6 |
| 13 | 3 |
| 14 | 2 |
| 15 | 3 |
| 16 | 5 |
| 17 | 2 |
| 19 | 2 |
| 20 | 3 |
| 21 | 1 |
| 22 | 2 |
| 24 | 3 |
| 25 | 1 |
| 26 | 1 |
| 27 | 41 |
| 29 | 6 |
| 30 | 1 |

### Collisioni rispetto alla chiave SQLite degli ingredienti

La coppia `(CODICE_AIC, PRINCIPIO_ATTIVO)` non è univoca: **81 gruppi**; righe coinvolte relative ad AIC dell'anagrafica: **179**. Lo schema condiviso usa `(drug_aic, ingredient)` come chiave: un upsert diretto perderebbe quantità/unità alternative. Non è stato eseguito alcun import o deduplicazione automatica.

| CODICE_AIC | PRINCIPIO_ATTIVO | QUANTITA | UNITA_MISURA |
| --- | --- | --- | --- |
| 022797017 | PREDNISOLONE | 3 | milligrammi |
| 022797017 | PREDNISOLONE | 4 | milligrammi |
| 025526029 | NORETISTERONE |  0.5 | milligrammi |
| 025526029 | NORETISTERONE |  0.8 | milligrammi |
| 025526029 | NORETISTERONE | 1 | milligrammi |
| 036275030 | NIFURATEL | 500 | milligrammi |
| 036275030 | NIFURATEL | (vuoto) | N.D. |
| 036275030 | NISTATINA | 200000 | international unit(s) |
| 036275030 | NISTATINA | (vuoto) | N.D. |
| 038900015 | DIENOGEST | 2 | milligrammi |
| 038900015 | DIENOGEST | 3 | milligrammi |
| 038900015 | DIENOGEST | (vuoto) | milligrammi |

## Variabili rilevanti e proposta di mapping, senza importazione

| Informazione / destinazione | Colonna reale | Proposta e limiti |
| --- | --- | --- |
| Drug.aic / drugs.aic | CODICE_AIC | Stringa esatta di 9 cifre; chiave candidata dell'anagrafica. |
| Drug.commercial_name | DENOMINAZIONE | Nome commerciale; non identifica da solo una confezione. |
| Drug.formulation | FORMA | Forma farmaceutica; Non nota va gestito come informazione incerta. |
| Drug.package | DESCRIZIONE | Descrizione testuale completa, include spesso dosaggio e contenuto. Nessuna colonna separata per numero pezzi/volume. |
| Drug.dosage / DrugIngredient.strength | QUANTITA + UNITA_MISURA (PA) | Composizione da progettare per ciascun ingrediente; molti vuoti/token. La descrizione non va parsata senza regole e test specifici. |
| DrugIngredient.ingredient | PRINCIPIO_ATTIVO (PA) | Relazione 1:N; conservare righe originali, gestire collisioni della chiave condivisa prima dell'import. |
| Principio attivo compatto | PA_ASSOCIATI | Testo aggregato dell'anagrafica; non sostituisce le righe PA strutturate. |
| Regime di fornitura | FORNITURA | Non esiste un campo dedicato nel modello attuale; conservare come metadato sorgente in futuro. |
| Stato amministrativo | STATO_AMMINISTRATIVO | Campo reale da conservare; nessun campo dedicato nello schema condiviso attuale. |
| Titolare AIC | CODICE_DITTA + RAGIONE_SOCIALE | Identità aziendale nell'anagrafica; non equivale a Seller, farmacia o venditore autorizzato. |
| Drug.source_url / source_retrieved_at | Manifest: source_url / downloaded_at | Provenienza dello snapshot; distinguere da eventuale data di efficacia del record. |
| Drug.online_sale_allowed | Nessuna colonna diretta | Mantenere None: regime/stato da soli non sono evidenza sufficiente per classificare la vendita online. |
| Drug.is_simulated | Origine ufficiale documentata dal manifest | False per questi dati reali; non mescolare con fixture demo. |
| Metadati aggiuntivi | TIPO_PROCEDURA, CODICE_ATC, LINK_FI, LINK_RCP, COD_FARMACO, COD_CONFEZIONE | Campi reali senza destinazione dedicata nel modello attuale; preservare gli originali e concordare eventuale estensione futura. |

## Tutte le confezioni associate a Tachipirina

Filtro letterale case-insensitive `DENOMINAZIONE` contiene `tachipirina`: **58 confezioni**, delle quali **30** con nome esattamente `TACHIPIRINA`. Il filtro più ampio include le varianti di marchio elencate sotto, senza equipararle alla denominazione esatta.

| Denominazione originale | Confezioni |
| --- | --- |
| TACHIPIRINA | 30 |
| TACHIPIRINA OROSOLUBILE | 14 |
| TACHIPIRINA FLASHTAB | 13 |
| TACHIPIRINAKID | 1 |

Tabella completa dopo join per AIC. Una confezione con più principi attivi può occupare più righe. Quantità e unità sono quelle letterali del PA, senza inferenza di dose per somministrazione.

Per queste confezioni, QUANTITA è vuota in **43 righe** e UNITA_MISURA in **43**. Il dosaggio eventualmente leggibile in DESCRIZIONE resta testo sorgente: non viene inventato un dosaggio strutturato per riempire il PA.

| CODICE_AIC | DENOMINAZIONE | PRINCIPIO_ATTIVO | QUANTITA | UNITA_MISURA | FORMA | DESCRIZIONE | FORNITURA | STATO_AMMINISTRATIVO |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 012745016 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sciroppo | 120 mg/5 ml sciroppo> flacone in PET da 120 ml con siringa dosatrice e bicchiere dosatore | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745028 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 500 MG COMPRESSE-10 COMPRESSE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745042 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | BAMBINI 250 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745055 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | BAMBINI 500 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745067 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | ADULTI 1000 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745079 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | PRIMA INFANZIA 125 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745081 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Gocce orali, soluzione | 100 mg/ml gocce orali, soluzione> flacone in vetro da 30 ml con contagocce | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745093 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 500 MG COMPRESSE-20 COMPRESSE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745117 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Granulato effervescente | 500 MG GRANULATO EFFERVESCENTE-20 BUSTINE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745129 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Granulato effervescente | 125 MG GRANULATO EFFERVESCENTE-20 BUSTINE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745143 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa effervescente | 1000 MG COMPRESSE EFFERVESCENTI - 12 COMPRESSE | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745168 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 500 MG COMPRESSE- 30 COMPRESSE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745170 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa |  1000 MG COMPRESSE - 8 COMPRESSE | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745182 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa |  1000 MG COMPRESSE - 16 COMPRESSE | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745218 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sciroppo | 120 MG/5 ML SCIROPPO SENZA ZUCCHERO- FLACONE DA 120 ML CON SIRINGA DOSATRICE E BICCHIERINO DOSATORE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745220 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Granulato per soluzione orale |  1000 MG GRANULATO PER SOLUZIONE ORALE - 16 BUSTINE | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745232 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Soluzione per infusione | 10 MG/ML SOLUZIONE PER INFUSIONE- 1 SACCA DA 50 ML | Medicinali soggetti a prescrizione medica da rinnovare volta per volta | Autorizzata |
| 012745244 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Soluzione per infusione | 10 MG/ML SOLUZIONE PER INFUSIONE- 12 SACCHE DA 50 ML | Medicinali soggetti a prescrizione medica da rinnovare volta per volta | Autorizzata |
| 012745257 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Soluzione per infusione | 10 MG/ML SOLUZIONE PER INFUSIONE- 1 SACCA D100 ML | Medicinali soggetti a prescrizione medica da rinnovare volta per volta | Autorizzata |
| 012745269 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Soluzione per infusione | 10 MG/ML SOLUZIONE PER INFUSIONE- 12 SACCHE DA 100 ML | Medicinali soggetti a prescrizione medica da rinnovare volta per volta | Autorizzata |
| 012745271 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | NEONATI 62, 5 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745283 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sospensione orale | 120 MG/5 ML SOSPENSIONE ORALE GUSTO VANIGLIA CARAMELLO- 1 FLACONE IN PET DA 120 ML CON ADATTATORE, SIRINGA DOSATRICE E BICCHIERINO DOSATORE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745307 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sospensione orale | 120 MG/5 ML SOSPENSIONE ORALE GUSTO FRAGOLA- 1 FLACONE IN PET DA 120 ML CON SIRINGA GRADUATA E BICCHIERE DOSATORE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745319 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Granulato per soluzione orale | ?1000 MG GRANULATO PER SOLUZIONE ORALE IN BUSTINA- 16 BUSTINE IN CARTA/AL/PE | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745321 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | ?NEONATI 62,5 MG SUPPOSTE? 20 SUPPOSTE IN BLISTER PVC/PE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745333 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | BAMBINI 250 MG SUPPOSTE- 20 SUPPOSTE IN BLISTER PVC/PE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745345 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | ?BAMBINI 500 MG SUPPOSTE? 20 SUPPOSTE IN BLISTER PVC/PE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745358 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | ?PRIMA INFANZIA 125 MG SUPPOSTE? 20 SUPPOSTE IN BLISTER PVC/PE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745360 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 1000 MG COMPRESSE- 24 COMPRESSE IN BLISTER PVC/AL | Medicinali soggetti a prescrizione medica | Autorizzata |
| 012745372 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sciroppo | ?120 MG/5ML SCIROPPO? FLACONE IN PET DA 240 ML CON SIRINGA DOSATRICE E BICCHIERE DOSATORE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 034329019 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 2 COMPRESSE ORODISPERSIBILI IN BLISTER | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329021 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 4 COMPRESSE ORODISPERSIBILI IN BLISTER | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329033 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 6 COMPRESSE ORODISPERSIBILI IN BLISTER | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329045 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 12 COMPRESSE ORODISPERSIBILI IN BLISTER | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329058 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 16 COMPRESSE ORODISPERSIBILI IN BLISTER | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329060 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 2 COMPRESSE ORODISPERSIBILI IN STRISCE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329072 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 4 COMPRESSE ORODISPERSIBILI IN STRISCE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329084 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 6 COMPRESSE ORODISPERSIBILI IN STRISCE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329096 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 12 COMPRESSE ORODISPERSIBILI IN STRISCE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329108 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa orodispersibile | 16 COMPRESSE ORODISPERSIBILI IN STRISCE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 034329110 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa dispersibile | 125 MG 12 COMPRESSE DISPERSIBILI | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 034329122 | TACHIPIRINA FLASHTAB | PARACETAMOLO | (vuoto) | (vuoto) | Compressa dispersibile | 250 MG 12 COMPRESSE DISPERSIBILI | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 034329146 | TACHIPIRINA FLASHTAB | PARACETAMOLO | 500 | milligrammi | Compressa orodispersibile | 500 MG COMPRESSE ORODISPERSIBILI - 8 COMPRESSE IN BLISTER PA/PVC/AL-AL/PET | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 040313013 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 250 | milligrammi | Granulato | 250 MG GRANULATO- 10 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313025 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 250 | milligrammi | Granulato | 250 MG GRANULATO- 20 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313037 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO FRAGOLA E VANIGLIA- 10 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313049 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO FRAGOLA E VANIGLIA- 12 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313052 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO FRAGOLA E VANIGLIA- 16 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313064 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO FRAGOLA E VANIGLIA- 20 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313076 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 1000 | milligrammi | Granulato | 1000 MG GRANULATO- 10 BUSTINE IN AL | Medicinali soggetti a prescrizione medica | Autorizzata |
| 040313088 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 1000 | milligrammi | Granulato | 1000 MG GRANULATO- 12 BUSTINE IN AL | Medicinali soggetti a prescrizione medica | Autorizzata |
| 040313090 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 1000 | milligrammi | Granulato | 1000 MG GRANULATO- 16 BUSTINE IN AL | Medicinali soggetti a prescrizione medica | Autorizzata |
| 040313102 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 1000 | milligrammi | Granulato | 1000 MG GRANULATO- 20 BUSTINE IN AL | Medicinali soggetti a prescrizione medica | Autorizzata |
| 040313114 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO CAPPUCCINO- 10 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313126 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO CAPPUCCINO- 12 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313138 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO CAPPUCCINO- 16 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 040313140 | TACHIPIRINA OROSOLUBILE | PARACETAMOLO | 500 | milligrammi | Granulato | 500 MG GRANULATO GUSTO CAPPUCCINO- 20 BUSTINE IN AL | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 048012013 | TACHIPIRINAKID | PARACETAMOLO | (vuoto) | (vuoto) | Sospensione orale | 120 MG/5 ML SOSPENSIONE ORALE GUSTO VANIGLIA CARAMELLO- 1 FLACONE IN PET DA 120 ML CON ADATTATORE, SIRINGA DOSATRICE E BICCHIERINO DOSATORE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |

## Ricerca esplorativa per paracetamolo

| Metrica | Risultato |
| --- | --- |
| paracetamolo_exact_ingredient_rows | 1442 |
| paracetamolo_exact_distinct_aic | 1442 |
| paracetamolo_exact_matched_anagrafica_aic | 558 |
| paracetamolo_contains_ingredient_rows | 1524 |
| paracetamolo_contains_distinct_aic | 1524 |
| paracetamolo_contains_matched_anagrafica_rows | 558 |
| paracetamolo_contains_matched_anagrafica_aic | 558 |
| paracetamolo_pa_associati_packages | 558 |

Il confronto esatto usa trim/casefold; il confronto contains conserva anche eventuali denominazioni più estese. Esportazione completa in `paracetamolo_all.csv`, incluse le righe PA senza corrispondenza nell'anagrafica (colonna anagrafica_match). Non vengono inventati nomi per questi AIC.

| PRINCIPIO_ATTIVO corrispondente | Righe |
| --- | --- |
| PARACETAMOLO | 1442 |
| PARACETAMOLO/ACIDO ACETILSALICILICO/CAFFEINA | 11 |
| PROPIFENAZONE/PARACETAMOLO | 6 |
| PARACETAMOLO/PROPIFENAZONE/CAFFEINA/TIAMINA | 6 |
| PARACETAMOLO/ISOPROPAMIDE IODURO/DIMETOFRINA/CAFFEINA/CLORFENAMINA/ACIDO ASCORBICO | 6 |
| PARACETAMOLO/ACIDO ACETILSALICILICO | 5 |
| PARACETAMOLO/CLORFENAMINA/CAFFEINA | 5 |
| PARACETAMOLO/TRAMADOLO CLORIDRATO | 5 |
| PARACETAMOLO/PROPIFENAZONE/CAFFEINA | 4 |
| PARACETAMOLO/FENILPROPANOLAMINA/CLORFENAMINA | 4 |
| PARACETAMOLO/MEPIRAMINA/NOREFEDRINA/CAFFEINA | 4 |
| DESTROMETORFANO/PARACETAMOLO/PSEUDOEFEDRINA/ACIDO ASCORBICO | 4 |
| ISOPROPAMIDE IODURO/PARACETAMOLO/DIFENIDRAMINA/CAFFEINA | 4 |
| PARACETAMOLO/PSEUDOEFEDRINA CLORIDRATO | 3 |
| PARACETAMOLO/CODEINA FOSFATO | 3 |
| PARACETAMOLO/FENILPROPANOLAMINA/DIFENIDRAMINA | 2 |
| PARACETAMOLO/ACIDO ASCORBICO | 2 |
| PARACETAMOLO/SALICILAMIDE/CAFFEINA/TRIPELENNAMINA | 2 |
| DESTROMETORFANO BROMIDRATO/PARACETAMOLO | 2 |
| PARACETAMOLO/FENIRAMINA/FENILEFRINA | 1 |
| PARACETAMOLO/CAFFEINA/FENILEFRINA CLORIDRATO | 1 |
| PARACETAMOLO/ACIDO ACETILSALICILICO/ACIDO ASCORBICO | 1 |
| PARACETAMOLO/CLORFENAMINA MALEATO/FENILPROPANOLAMINA CLORIDRATO | 1 |

Differenze tra ricerca nel PA dettagliato e PA_ASSOCIATI: AIC nel testo compatto ma senza match PA **0**; AIC comuni con match PA ma senza match compatto **0**. Gli elenchi sono conservati nel profilo JSON.

Esempi reali: prime 20 righe con nome disponibile, ordinate per AIC; tutte le righe sono nell'export locale.

| CODICE_AIC | DENOMINAZIONE | PRINCIPIO_ATTIVO | QUANTITA | UNITA_MISURA | FORMA | DESCRIZIONE | FORNITURA | STATO_AMMINISTRATIVO |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 004172021 | ANTIREUMINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 10 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004336044 | SARIDON | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE- 10 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004336083 | SARIDON | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE- 5 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004336107 | SARIDON | PARACETAMOLO | (vuoto) | (vuoto) | Compressa |  COMPRESSE - 20 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558134 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-1 COMPRESSA | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558146 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-2 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558159 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-4 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558161 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-8 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558173 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-10 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558185 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | COMPRESSE-12 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558197 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa effervescente | COMPRESSE EFFERVESCENTI CON VITAMINA C- 10 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 004558209 | NEO NISIDINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa effervescente | COMPRESSE EFFERVESCENTI CON VITAMINA C- 20 COMPRESSE | Medicinali non soggetti a prescrizione medica, da banco. | Autorizzata |
| 012745016 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Sciroppo | 120 mg/5 ml sciroppo> flacone in PET da 120 ml con siringa dosatrice e bicchiere dosatore | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745028 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 500 MG COMPRESSE-10 COMPRESSE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745042 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | BAMBINI 250 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745055 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | BAMBINI 500 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745067 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | ADULTI 1000 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745079 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Supposta | PRIMA INFANZIA 125 MG SUPPOSTE- 10 SUPPOSTE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745081 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Gocce orali, soluzione | 100 mg/ml gocce orali, soluzione> flacone in vetro da 30 ml con contagocce | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |
| 012745093 | TACHIPIRINA | PARACETAMOLO | (vuoto) | (vuoto) | Compressa | 500 MG COMPRESSE-20 COMPRESSE | Medicinali non soggetti a prescrizione medica ma non da banco | Autorizzata |

## Criticità e informazioni mancanti

- I due file hanno domini AIC differenti: il PA non va trattato come tabella già filtrata alla sola anagrafica corrente. L'assenza nell'altro file non documenta il motivo amministrativo.

- Quantità e unità mancanti, token N.D./Non nota, spazi esterni e collisioni degli ingredienti impediscono un mapping automatico senza perdita. Non usare zeri/valori predefiniti per colmare dati mancanti.

- PRINCIPIO_ATTIVO contiene anche descrizioni composite con slash, visibili nella ricerca paracetamolo. Una riga PA non garantisce quindi in ogni caso un singolo ingrediente già normalizzato: nessuna suddivisione automatica è stata applicata.

- Non esistono colonne autonome per dosaggio complessivo, dimensione numerica della confezione o vendibilità online. DESCRIZIONE combina informazioni non ancora normalizzate.

- Lo schema Drug richiede dosage, formulation e package non vuoti: record incompleti dovranno essere messi in quarantena o gestiti con un'estensione condivisa, senza fabbricare valori. La chiave degli ingredienti richiede una decisione condivisa prima dell'import definitivo.

- L'anagrafica non è un registro dei venditori e non contiene offerte, prezzi, disponibilità o autorizzazioni delle farmacie. Nessuna di queste informazioni è ricavata per deduzione.

- L'encoding originale è ambiguo per file solo ASCII; si documenta una decodifica compatibile anziché attribuire con certezza una codifica non dichiarata. Gli hash identificano esattamente i byte analizzati.

- La pagina istituzionale descrive anche informazioni generali del catalogo, ma l'analisi usa soltanto le colonne realmente presenti in questi due CSV. Timestamp del download e intestazioni HTTP non dimostrano freschezza documentale di ogni riga.

- L'atomicità dello snapshot è locale: i due file vengono scaricati in richieste separate e la fonte non fornisce qui un identificatore comune di versione che ne dimostri l'aggiornamento nello stesso istante.
