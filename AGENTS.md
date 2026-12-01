# PharmaSafe — regole di sviluppo

- Python 3.11+. Eseguire i comandi dalla radice della repository.
- Contratti condivisi: `src/models.py`, `src/interfaces.py`, `src/database.py`, `src/schema.sql`.
  Concordare modifiche incompatibili tra i responsabili dei cinque moduli.
- Offline: ingestion → crawler → verification → pubblicazione. Online: search → ui.
- Search e UI non devono eseguire richieste HTTP, crawling o verifiche documentali.
- Fail-safe: dato mancante, errore, esito incerto/scaduto o controllo obbligatorio assente
  impediscono la pubblicazione. Non sostituire controlli con valori predefiniti favorevoli.
- Usare `Database.publish_offer()` per pubblicare e `read_verified_offers()` per leggere.
  Le scritture dirette SQL sono riservate a migrazioni/test e all'import AIFA batch
  transazionale in `src/ingestion/aifa.py`; non sono API per Search/UI.
- Conservare AIC come stringa di 9 cifre, importi in centesimi e date UTC con timezone.
- Fixture esclusivamente sintetiche, domini `.invalid`, nessuna affermazione di autorizzazione reale.
- Non mescolare dati demo e dati reali: database separati e flag `is_simulated` coerenti.
- Prima di consegnare: `python -m pytest -q` e inizializzazione DB idempotente.
- Nessuna implementazione di controllo simulato può essere usata in produzione.
