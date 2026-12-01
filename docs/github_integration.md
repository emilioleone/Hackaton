# Condivisione della Data Pipeline e integrazione con Computer 2

Repository: https://github.com/emilioleone/Hackaton

Branch da integrare: `feature/data-pipeline`. Branch Search osservato su origin:
`feature/search-app`. L'operazione di condivisione pubblica solo il branch della
Data Pipeline; main e il branch Search rimangono separati fino alla revisione.

## Pull request verso main

1. Aprire https://github.com/emilioleone/Hackaton/compare/main...feature/data-pipeline?expand=1
2. Selezionare **base: main**, **compare: feature/data-pipeline**.
3. Titolo: **Implement AIFA real database ingestion and schema v2**.
4. Inserire la descrizione proposta sotto e richiedere la revisione del Computer 2.
5. Controllare Files changed, contratto v2 e risultato dei test; risolvere eventuali
   conflitti conservando sia le API aggiornate sia il lavoro Search/frontend.
6. Dopo l'approvazione, usare il merge della PR e aggiornare main con
   `git fetch origin` e `git pull --ff-only origin main` sul branch main pulito.

Descrizione proposta:

> La Data Pipeline acquisisce e valida gli snapshot ufficiali AIFA e costruisce
> un database SQLite reale con 160.119 confezioni e 180.486 righe PA associate.
> Tutte le 340.245 righe PA sono conservate nello staging, comprese quelle non
> riconciliate. La pubblicazione del DB avviene dopo import transazionale e controlli
> di integrità; le build identiche riutilizzano il file senza duplicare dati.
>
> Lo schema v2 conserva le sei tabelle condivise e il formato FTS5. Introduce una
> PK indipendente degli ingredienti, campi derivati nullable e provenienza degli
> snapshot. Computer 2 deve aggiornare il core condiviso e usare proiezioni esplicite
> o l'API DB aggiornata. I dati commerciali esistenti vengono preservati e le
> pubblicazioni interessate da un nuovo catalogo vengono revocate.
>
> Validazione: 118 test superati; foreign_key_check senza violazioni e
> integrity_check=ok sul DB reale; idempotenza verificata. Parsing conservativo,
> con NULL e motivazione per i casi non determinabili. Nessun nuovo Search Engine
> o frontend. DB binari, CSV originali, ambienti, cache e credenziali sono esclusi.
>
> Riferimenti: docs/database_contract.md, docs/computer2_data_pipeline_note.md,
> reports/aifa_data_profile.md e reports/aifa_database_report.md.

La PR non viene aperta o unita automaticamente da questa procedura di push.

## Aggiornamento del Computer 2 sul proprio branch Search

Eseguire dalla radice della propria copia della repository. Prima di iniziare,
`git status --short` deve essere vuoto: salvare eventuale lavoro locale con un
commit selettivo sul proprio branch. La sequenza seguente incorpora la Data Pipeline
nel branch Search mediante merge, mantenendo la cronologia del Computer 2.

```powershell
git status --short
git fetch origin
git switch feature/search-app
git merge origin/feature/data-pipeline
python -m pip install -r requirements.txt
python -m pytest -q
python -m scripts.download_data
python -m scripts.build_database --no-download
$env:PHARMASAFE_DB = "data/processed/pharmasafe.db"
```

Se il proprio branch Search ha un altro nome, usare quel nome nel comando switch.
In caso di conflitto, completare la risoluzione e il merge prima dei comandi Python:
`git status` elenca i file, poi `git add <file-risolti>` e `git merge --continue`.
Le modifiche al core v2 sono documentate nel contratto; nessuna scelta automatica
"ours/theirs" deve sostituire la revisione dei file condivisi.

Il DB da 481.353.728 byte del Computer 1 non è su GitHub: viene rigenerato localmente
dagli URL ufficiali. Gli snapshot scaricati in un giorno successivo possono avere
conteggi e hash diversi. Per usare copie già presenti e valide è sufficiente il
comando build con `--no-download`; la risoluzione passa dal manifest locale.

Prima di collegare la ricerca al DB reale verificare:

- `drug_ingredients` è una relazione 1:N; la PK è id, non la coppia AIC/nome.
- dosage, formulation e package possono essere NULL; conservare i valori mancanti.
- Il vecchio `SELECT * FROM drugs` passato direttamente a Pydantic con extra=forbid
  va sostituito dalle proiezioni esplicite o da Database.get_drug/list_drugs.
- Le colonne FTS5 rimangono aic, commercial_name, dosage, formulation, package,
  ingredients; gli AIC rimangono TEXT con nove cifre.
- Le offerte si leggono con Database.read_verified_offers; i tre stati preliminari
  ELIGIBLE/NOT_ELIGIBLE/UNKNOWN non verificano venditori o offerte.

Dopo il merge della PR, per aggiornare un main locale pulito:

```powershell
git switch main
git pull --ff-only origin main
```

Il branch Search può quindi incorporare `origin/main` tramite merge. La pubblicazione
del lavoro Search rimane sotto il controllo del Computer 2.
