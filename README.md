# PharmaSafe

Infrastruttura iniziale per l'hackathon Codemotion **“Farmaci Online Sicuri – Il clic giusto”**.
Motore verticale informativo per medicinali e venditori preventivamente verificati.
L'infrastruttura fornisce contratti, persistenza, fixture e UI minima; i cinque servizi
di dominio sono interfacce da implementare. Le fasi Data Pipeline 1 e 2 aggiungono
download, analisi esplorativa e costruzione effettiva del database reale AIFA.

**La demo usa esclusivamente dati sintetici. Nessun farmaco, venditore, AIC o
controllo rappresenta un'autorizzazione reale.** Non viene svolto scraping.

## Avvio rapido

Richiede Python 3.11+ con SQLite/FTS5. Dalla radice della repository, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.seed_demo --extended
streamlit run app.py
```

Su Linux/macOS attivare con `source .venv/bin/activate`.
L'app è disponibile sull'indirizzo locale indicato da Streamlit, normalmente
`http://localhost:8501`. Per verificare:

```powershell
python -m pytest -q
python -m scripts.init_db --db data/processed/check.sqlite3
python -m scripts.init_db --db data/processed/check.sqlite3
```

`init_db` crea un DB vuoto, senza fixture. `seed_demo` crea schema e fixture in un
DB dedicato e mostra le esclusioni; ripeterlo aggiorna gli snapshot simulati e
appende nuovi esiti. La validità delle evidenze demo è di 24 ore dall'esecuzione:
rieseguire il comando per rigenerarle. Non caricare fixture in database reali.
L'opzione `--extended` aggiunge le fixture del pitch a quelle di base. La demo
estesa contiene 27 confezioni e 8 venditori simulati. Alcune pubblicazioni di
esempio sono intenzionalmente scadute.

`.env.example` documenta le variabili da esportare nella shell. La modalità
predefinita è `demo` e usa `data/processed/demo.sqlite3`. Per leggere un database
popolato dalla pipeline reale, impostare `PHARMASAFE_MODE=real` e, se diverso da
`data/processed/pharmasafe.sqlite3`, il percorso `PHARMASAFE_DB`. L'app apre il
file in sola lettura e rifiuta dati incompatibili con la modalità.

Nella demo provare `DemoCalma` per scegliere tra due confezioni,
`simulatina 100mg 10 compresse` per aprire un risultato specifico,
`democlma` per il fuzzy e `000000003` per la confezione non vendibile online.
Prova anche `Cerco la confezione di DemoCalma da 100 milligrammi`.
Un refuso genera una proposta da confermare prima di accedere alle offerte.
Le schede riportano principio attivo, confezione e fonti. Il pannello
**Perché questa offerta viene mostrata?** contiene gli esiti e le evidenze
registrati. **Come funziona** spiega la tripla verifica e rimanda alle fonti
istituzionali. Le offerte sono ordinate per identificativo del venditore e
dell'offerta.
Le schede pubbliche omettono i prezzi in entrambe le modalità. La fonte del
venditore è in evidenza e apre la scheda locale in demo o il riferimento
HTTPS disponibile nel database reale.

**Index Monitor** separa offerte acquisite, analizzate, pubblicate, consultabili
ed escluse, con grafici per esiti ed esclusioni. Le analizzate hanno almeno un
controllo registrato. Le pubblicate sono le righe correnti in `verified_index`,
incluse quelle scadute. Le escluse sono le analizzate fuori dall'insieme
consultabile. La copertura è la quota di AIC con offerte valide. La latenza
mostrata è misurata nella sessione corrente. Il benchmark storico sulla demo
base era di 0,67 ms di mediana e 2,98 ms al 95° percentile su 600 ricerche
locali del motore.

## Architettura e responsabilità

```text
OFFLINE
snapshot AIFA + Ministero → ingestion → catalogo farmaci e venditori
cataloghi autorizzati     → crawler   → raw_offers
snapshot + evidenze      → verification → verification_log
                         → Database.publish_offer() → verified_index

ONLINE
query → search (catalogo FTS5 + RapidFuzz) → scelta confezione se ambigua
      → read_verified_offers(AIC) → ui
```

Search e UI non devono acquisire evidenze, contattare venditori, eseguire crawling
o verifiche documentali. Possono soltanto leggere il catalogo locale e le offerte
già pubblicate, filtrando gli esiti scaduti. La ricerca usa AIC esatto,
testo normalizzato, FTS5 e RapidFuzz con selezione esplicita per i risultati
ambigui o fuzzy.

| Modulo / responsabile | Interfaccia pubblica in `src/interfaces.py` | Lavoro previsto e consegna |
| --- | --- | --- |
| 1 — `src/ingestion` | `IngestionService.fetch_snapshot(source_url, destination)` → `Path`; `load_drugs(source: Path)` → `(Sequence[Drug], Sequence[DrugIngredient])`; `load_sellers(source: Path)` → `Sequence[Seller]` | Acquisizione offline di snapshot ufficiali, parsing e normalizzazione con provenienza; scrittura catalogo tramite DB. |
| 2 — `src/crawler` | `CrawlerService.crawl(seller, drugs)` → `Iterable[RawOffer]` | Crawling offline dei cataloghi ammessi; estrazione offerte, gestione limiti/errori; nessuna pubblicazione. |
| 3 — `src/verification` | `VerificationService.verify(offer, drug, ingredients, seller, *, subject_hash, now)` → `Sequence[VerificationCheck]` | Verifiche documentali offline, evidenze, scadenze ed esiti. Registra gli esiti e chiede al DB di pubblicare. |
| 4 — `src/search` | `SearchService.search(query, *, selected_aic=None)` → `SearchResult` | Interpretazione nome, principio attivo, AIC, dosaggio, formulazione e confezione; FTS5/RapidFuzz; disambiguazione obbligatoria se ambigua. |
| 5 — `src/ui` | `UIService.render(search: SearchService)` → `None` | UI Streamlit, scelta confezione e offerte, provenienza, scadenza, segnalazione dati simulati. Il punto d'ingresso minimo attuale è `src.ui.app.main()`. |

Le interfacce sono `typing.Protocol`: non contengono implementazioni né attività
implicite. Ogni package riesporta il proprio contratto. Nessuno sviluppatore deve
inventare un formato alternativo per modelli, esiti o tabelle.

### Integrazione con il database reale

L'app usa `Database(path, read_only=True)`, `list_drugs()` e
`read_verified_offers(aic)`. Legge i metadati locali di catalogo, FTS,
venditori, evidenze e indice con query SQLite. Le offerte consultabili sono
quelle restituite da `read_verified_offers()`. La dashboard usa
i metadati delle offerte grezze per gli aggregati.

Prima del passaggio ai dati reali, eseguire lo smoke test in sola lettura
e avviare Streamlit con la configurazione reale:

```powershell
$env:PHARMASAFE_MODE = "real"
$env:PHARMASAFE_DB = "C:/percorso/pharmasafe.sqlite3"
python -m scripts.smoke_search
streamlit run app.py
```

Il [contratto d'integrazione frontend-backend](docs/frontend_backend_contract.md)
elenca informazioni, formati e comportamenti da concordare con il Computer 1.
Un eventuale parser LLM richiede una decisione architetturale condivisa.

## Contratti condivisi

`src/models.py` contiene modelli Pydantic v2 con campi extra vietati:

- `Drug`: confezione identificata da AIC di 9 cifre **in formato stringa**, nome,
  dosaggio, formulazione, confezione, vendibilità online e provenienza.
  In v2 dosaggio, formulazione e confezione possono essere NULL; nessun valore
  fittizio viene inserito per renderli obbligatori. Le offerte incomplete restano bloccate.
- `DrugIngredient`: AIC, principio attivo e quantità eventuale.
- `Seller`: identità, hostname, stato/riferimento di autorizzazione e provenienza.
- `RawOffer`: riferimento a confezione e venditore, URL HTTPS, titolo, prezzo in
  centesimi, valuta, disponibilità e data acquisizione; i dati mancanti restano tali.
- `VerificationCheck`: controllo, esito `pass/fail/uncertain`, fingerprint del
  contesto, evidenza, dettagli, data esecuzione e scadenza.
- `VerifiedOffer`: offerta pubblicata, fingerprint, data pubblicazione e scadenza.
- `SearchResult`: query, candidati, confezione selezionata, offerte e richiesta di
  disambiguazione. Offerte senza confezione o per AIC diversi sono rifiutate.

Date con timezone obbligatoria, normalizzate in UTC nella persistenza. I modelli
sono immutabili; usare nuovi oggetti validati per gli aggiornamenti. I flag
`is_simulated` di offerta, medicinale, venditore e controlli devono coincidere.
Istanziare `VerifiedOffer` non certifica un'offerta e non la pubblica.

### API SQLite

`src/database.py` espone `Database(path, *, read_only=False)` come context manager:

| Metodo | Contratto |
| --- | --- |
| `initialize()` | Crea schema v2 idempotente o migra v1 in transazione; richiede FTS5; nessun download. |
| `upsert_drug(drug)`, `upsert_ingredient(ingredient)`, `upsert_seller(seller)`, `upsert_raw_offer(offer)` | Scritture offline con FK; gli aggiornamenti invalidano gli indici correlati. |
| `list_drugs()`, `get_drug(aic)` | Letture tramite modello condiviso; la lista esclude confezioni archiviate. |
| `subject_hash(offer_id)` | SHA-256 del contesto corrente: offerta, medicinale, ingredienti, venditore. |
| `record_check(check)` | Appende un esito e revoca la precedente pubblicazione dell'offerta. |
| `publish_offer(offer_id, *, now=None)` | Pubblica atomicamente o solleva `PublicationError`; l'offerta respinta viene rimossa dall'indice. |
| `read_verified_offers(drug_aic, *, now=None)` | Restituisce solo offerte pubblicate ancora valide; nessuna rete e nessuna scrittura. |
| `close()` | Chiude la connessione. |

`now` è iniettabile per i test; in esecuzione normale usare il clock UTC del DB.
`src/schema.sql` definisce le sei tabelle richieste (`drugs`, `drug_ingredients`,
`sellers`, `raw_offers`, `verification_log`, `verified_index`), indici, trigger di
revoca e `drugs_fts`. FTS indicizza nome, dosaggio, formulazione, confezione e
principi attivi. Per AIC usare il confronto esatto sulla chiave `drugs.aic`;
`aic` in FTS è `UNINDEXED`. Lo storico delle verifiche è append-only: il nuovo
esito si aggiunge, non sovrascrive quello precedente. Schema versionato tramite
`PRAGMA user_version=2`; la migrazione da v1 è in `src/migrations.py`, con impatto
documentato in `docs/database_contract.md`. `drug_ingredients` usa ora una PK `id`
per conservare le righe PA distinte; le colonne precedenti restano disponibili.

### Pubblicazione fail-safe

Sono obbligatori tutti i controlli in `REQUIRED_CHECKS`:

| Nome | Evidenza che il modulo verification dovrà produrre offline |
| --- | --- |
| `seller_authorization` | Presenza e validità del venditore nel registro acquisito. |
| `domain_match` | Corrispondenza del dominio dell'offerta al dominio autorizzato. |
| `drug_identity` | Corrispondenza esatta della confezione identificata tramite AIC. |
| `online_sale_eligibility` | Vendibilità online della specifica confezione secondo fonti ufficiali. |
| `offer_consistency` | Coerenza dei dati estratti dell'offerta e della confezione. |

Questi nomi definiscono il contratto tecnico; i criteri documentali e le relative
fonti ufficiali devono essere implementati e validati nel modulo verification.
Il solo confronto di un URL o un flag non sostituisce le evidenze richieste.

La pubblicazione richiede inoltre prezzo presente, valuta EUR, disponibilità
positiva, almeno un principio attivo, riferimento di autorizzazione presente,
flag positivi di autorizzazione/vendibilità e hostname esatto del venditore.
L'ultimo esito inserito di **ciascuno** dei cinque controlli deve essere `pass`,
non futuro, non scaduto, sul fingerprint corrente e con flag simulato coerente.
Un nuovo `fail/uncertain` non viene nascosto da un vecchio `pass`.

La scadenza pubblicata è la minima scadenza dei controlli. Modifiche al contesto
revocano l'indice e richiedono nuove verifiche. La lettura ricontrolla localmente
l'integrità dei dati e degli esiti memorizzati per escludere record scaduti o
incoerenti: non esegue verifiche documentali e non recupera offerte da `raw_offers`.

L'API DB è il punto di pubblicazione condiviso. SQLite non offre isolamento di
privilegi a livello tabella: chi dispone di accesso SQL arbitrario può aggirare
l'API. La UI apre il file in sola lettura; in produzione separare processi,
permessi filesystem e job offline. Le letture difensive non sostituiscono questo
isolamento. Le TTL di ciascuna fonte, l'acquisizione delle evidenze e le politiche
di aggiornamento reali sono responsabilità della pipeline offline futura.

## Struttura

```text
requirements.txt, README.md, AGENTS.md, .gitignore, .env.example, pytest.ini
.streamlit/config.toml  telemetria Streamlit disabilitata
data/
  raw/                 snapshot ufficiali originali (non versionati)
  processed/           database e dati derivati (non versionati)
  demo/                fixture JSON e documentazione, esclusivamente simulate
src/
  models.py            contratti dati
  interfaces.py        Protocol dei cinque servizi
  database.py          API SQLite e pubblicazione
  schema.sql           schema condiviso v2, FTS5 e revoche
  migrations.py        migrazione transazionale v1 → v2
  demo.py              loader di fixture, estraneo alle verifiche reali
  ingestion/           modulo 1
  crawler/             modulo 2
  verification/        modulo 3
  search/              modulo 4
  ui/app.py            interfaccia Streamlit invocata da app.py
scripts/
  init_db.py           inizializzazione DB vuoto
  seed_demo.py         preparazione DB demo
tests/                 modelli, schema, fail-safe e smoke test UI
```

## Verifiche e limiti di questa fase

I test coprono inizializzazione ripetuta, FTS5, FK, log append-only, fixture,
controlli obbligatori, esiti negativi/incerti, scadenza, fingerprint obsoleto,
modifiche ai dati, separazione dati simulati/reali, modello di disambiguazione
e UI Streamlit con accesso di rete bloccato nel test.

Sono disponibili import AIFA e parsing farmaceutico conservativo; restano da realizzare
gli adattatori di altre fonti ufficiali, il crawler, le verifiche documentali effettive,
il ranking/query parser e l'integrazione dei
cinque servizi. Non sono presenti raccomandazioni terapeutiche, checkout o una
dimostrazione di conformità normativa. Le dipendenze hanno intervalli di versione:
prima della distribuzione concordare e versionare un lockfile riproducibile.

Nell'ambiente iniziale di lavoro il comando `python` puntava a uno stub Windows
non eseguibile. Per le verifiche è stato predisposto un runtime portabile locale
Python 3.12.8 in `.runtime/` (ignorato da Git). Se ancora presente, i comandi
possono essere eseguiti sostituendo `python` con `.\.runtime\python\python.exe`.
Per lo sviluppo ordinario usare l'ambiente virtuale descritto sopra.

## Data Pipeline — fase 1: acquisizione e analisi AIFA

Sul branch `feature/data-pipeline`, dopo l'installazione delle dipendenze:

```powershell
python -m scripts.download_data
python -m scripts.inspect_aifa
```

Nell'ambiente Windows con il runtime portabile già predisposto:

```powershell
.\.runtime\python\python.exe -m scripts.download_data
.\.runtime\python\python.exe -m scripts.inspect_aifa
```

Il download usa `requests` e le due sorgenti pubblicate nella pagina istituzionale
[Liste dei farmaci AIFA](https://www.aifa.gov.it/liste-dei-farmaci):

- `https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv`
- `https://drive.aifa.gov.it/farmaci/PA_confezioni.csv`

Gli originali sono salvati **senza alterarne i byte** in
`data/raw/aifa/snapshots/<snapshot_id>/<nome>.csv`. Il puntatore allo snapshot
corrente è `data/raw/aifa/manifest.json`, con timestamp UTC, URL iniziale/effettivo,
dimensioni, SHA-256, intestazioni HTTP e formato rilevato. Entrambi i file devono
essere non vuoti, tabellari, parsabili integralmente e avere le colonne identificative
attese: solo allora il nuovo manifest sostituisce atomicamente il precedente.
Un errore non sovrascrive lo snapshot valido; gli snapshot precedenti restano locali.
Non viene disabilitata la verifica TLS. I timeout predefiniti sono 10 s connessione,
60 s lettura, con controllo del tempo totale di 300 s tra i blocchi ricevuti e un
limite di 200 MiB per file. Per configurarli:

```powershell
python -m scripts.download_data --output-dir data/raw/aifa --connect-timeout 10 --read-timeout 90 --total-timeout 600
python -m scripts.inspect_aifa --raw-dir data/raw/aifa --output-dir data/processed/aifa --report reports/aifa_data_profile.md
```

L'analisi verifica dimensioni e hash del manifest prima di leggere con Pandas.
Tutte le colonne restano stringhe, con inferenza NA disabilitata e zeri iniziali
degli AIC preservati. Produce:

- `reports/aifa_data_profile.md`: report versionabile, con tutte le colonne,
  qualità dei dati, frequenze complete di fornitura/stato, chiavi e cardinalità,
  tutte le confezioni associate a Tachipirina, esempi paracetamolo e mapping proposto.
- `data/processed/aifa/<snapshot_id>/profile.json`: statistiche riproducibili e provenienza.
- `value_counts/<dataset>/<colonna>.csv`: tutti i valori distinti e frequenze delle 19 colonne.
- `tachipirina_all.csv`, `paracetamolo_all.csv`, `ingredient_key_collisions.csv`:
  estratti reali completi, con AIC conservati come testo nei CSV (anche il software
  che li apre deve essere configurato per leggerli come testo).

Originali ed elaborati sotto `data/` sono già esclusi da Git: **non usare `git add -f`**
per caricare i CSV. Questi due script di download/profiling non accedono a SQLite, non assegnano
`online_sale_allowed`, non modificano crawler/verification/UI e non contattano farmacie.
Le fixture demo restano separate; non vengono usate nell'analisi ufficiale.
I test del trasporto usano piccoli payload isolati esclusivamente per simulare errori
HTTP, file malformati e perdita di integrità, mai per generare il report AIFA.

Nello snapshot iniziale: 160.119 confezioni e 340.245 righe PA, join 1:N su
`CODICE_AIC`; attenzione alla coppia AIC/principio attivo non sempre univoca rispetto
alla chiave SQLite condivisa. La soluzione va concordata prima di qualsiasi import.
Download e analisi sono stati eseguiti sui dati ufficiali; suite completa della fase:
**58 test superati**, inclusa la conservazione dello snapshot su errori di download.

Verifica iniziale completata il 1 dicembre 2026 con Python 3.12.8 e SQLite 3.45.3:
**41 test superati** (`python -m pytest -q`), inizializzazione DB eseguita due volte,
seed con 1 offerta pubblicata e 3 escluse, `pip check` senza conflitti. Avvio reale
Streamlit verificato in modalità headless: endpoint locale di salute HTTP 200 `ok`;
il processo di prova è stato terminato. I test AppTest verificano anche selezione
della confezione, rendering dell'offerta e assenza di offerte per la seconda confezione.

## Data Pipeline — fase 2: database reale AIFA

```powershell
python -m scripts.build_database --no-download
python -m pytest -q --junitxml=data/processed/aifa_tests.xml
python -m scripts.build_database --no-download --test-results data/processed/aifa_tests.xml
$env:PHARMASAFE_DB = "data/processed/pharmasafe.db"
```

Nell'ambiente corrente sostituire `python` con `.\.runtime\python\python.exe`.
La prima esecuzione costruisce fisicamente il DB; la seconda, con gli stessi CSV
e codice, ne verifica il contenuto senza riscriverlo e aggiorna report/manifest
con il risultato JUnit di Pytest. Per consentire il download ufficiale soltanto
quando gli originali mancano o non sono integri, omettere `--no-download`.

Destinazioni predefinite:

- `data/processed/pharmasafe.db`: SQLite reale, separato da demo.sqlite3 e dal
  precedente pharmasafe.sqlite3 vuoto creato dallo scheletro iniziale.
- `data/processed/pharmasafe.db.manifest.json`: SHA-256 del DB, byte, timestamp UTC,
  schema, hash del codice, riferimenti e hash degli originali, controlli SQL e test.
- `reports/aifa_database_report.md`: conteggi e distribuzioni reali, schema fisico,
  esempi Tachipirina, ricerche, copertura del parsing e limitazioni.
- `docs/database_contract.md`: contratto v2, migrazione, tipi/FK e query SQL per Search.
- `docs/computer2_data_pipeline_note.md`: nota tecnica da inoltrare al Computer 2.

È possibile scegliere la destinazione con `--db <file>` e il report con
`--report <file>`. Gli originali sono risolti tramite il manifest nelle directory
immutabili `data/raw/aifa/snapshots/`; non è necessario duplicarli nei percorsi diretti.

La build importa ogni confezione in `drugs`, ogni riga PA associata in
`drug_ingredients` con identificativo indipendente, tutte le 19 colonne originali
nelle tabelle raw JSON e ogni PA non riconciliato nello staging. Mancanti tipizzati
come NULL, senza inventare record o dosaggi. I codici restano TEXT; i nomi normalizzati
sono aggiuntivi, la denominazione ufficiale non viene sovrascritta.

Parsing deterministico per masse, concentrazioni, forme e confezioni comuni:
ambiguità, multipack, potenze non supportate e composizioni multiple conservano
NULL negli scalari interessati e una motivazione. La percentuale riportata misura
la copertura delle regole, non un'accuratezza globale dimostrata sul dataset.
Il dizionario esplicito dei regimi è in `src/ingestion/normalization.py`, basato su
[AIFA](https://www.aifa.gov.it/regime-di-fornitura-dei-farmaci) e
[Ministero](https://www.salute.gov.it/new/it/tema/farmacie/autorizzazione-alla-vendita-line/).
`ELIGIBLE`, `NOT_ELIGIBLE`, `UNKNOWN` riguardano il solo prerequisito del medicinale;
non verificano venditori o offerte. Il bool legacy proietta questi stati in 1/0/NULL.

La struttura FTS5 condivisa rimane invariata. Le modifiche necessarie sono PK
indipendente degli ingredienti, campi derivati nullable e colonne/tabelle aggiuntive.
Computer 2 deve aggiornare il core condiviso v2 e usare proiezioni esplicite o
l'API aggiornata: passare `SELECT *` al vecchio modello Pydantic non è compatibile
con le colonne aggiuntive. Nessun Search Engine o frontend alternativo è introdotto.

Eseguire la ricostruzione offline con i writer commerciali fermi. Un DB esistente
viene clonato e salvato anche in `data/processed/backups/`; il file finale viene
sostituito soltanto dopo import, riconciliazione, controllo FK e integrity-check.
Le offerte grezze, i venditori e i log preesistenti vengono preservati; un nuovo
snapshot revoca le pubblicazioni e archivia le confezioni uscite dal catalogo,
senza dedurne uno stato amministrativo. I lettori devono riaprire il DB dopo il replace.
Le build identiche non duplicano righe né invalidano nuovamente le offerte.

Il DB demo viene rifiutato come destinazione e non viene migrato dalla build.
DB, backup, manifest e CSV pesanti rimangono esclusi da Git. Nessun commit o push
viene eseguito automaticamente.
