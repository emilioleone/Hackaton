# Integrazione tra frontend e backend

Il frontend usa lo schema SQLite v1, i modelli Pydantic e le interfacce già
condivise. Apre il database in sola lettura. Usa `Database.list_drugs()` per
il catalogo e `Database.read_verified_offers(aic)` come punto di lettura
delle offerte. `SearchService.search()` produce `SearchResult` e la pagina
Cerca implementa `UIService.render()`. AIC, prezzi e date mantengono i tipi
condivisi. Le statistiche sulle offerte grezze usano aggregati.

Le righe seguenti sono **proposte da concordare**. Formati e sorgenti previsti
descrivono il dato richiesto al Computer 1.

| Informazione | Perché serve | Formato atteso | Fonte prevista | Priorità | Comportamento attuale | Modifica da concordare |
| --- | --- | --- | --- | --- | --- | --- |
| Regime di fornitura per AIC | Distinguere prescrizione, altri blocchi e stato sconosciuto | Codice ufficiale e descrizione opzionale per AIC di nove cifre | Dataset ufficiale AIFA | Alta | Espone vendibilità e indisponibilità del motivo specifico | Metadati catalogo per AIC |
| Fonte e data del regime | Rendere tracciabile la classificazione | Riferimento alla fonte e date UTC di acquisizione e aggiornamento se note | Snapshot AIFA | Alta | Espone fonte generale e data di acquisizione del catalogo | Provenienza associata al regime |
| Stato amministrativo | Spiegare la validità amministrativa della confezione | Stato ufficiale, data di efficacia se presente e fonte | Fonti ufficiali AIFA | Alta | Omette lo stato specifico | Metadato con provenienza per AIC |
| Evidenze granulari sul medicinale | Motivare identità, principio attivo, dosaggio e confezione separatamente | Tipo, esito, motivazione, riferimento, date UTC e fingerprint | Evidenze della pipeline offline | Media | Visualizza il controllo aggregato registrato | Contratto per evidenze granulari con semantica di pubblicazione concordata |
| Evidenze del logo ministeriale | Rendere visibile il riscontro sul logo | Esito e riferimento allo snapshot con date UTC | Evidenza acquisita offline e documentazione del Ministero | Media | Omette la verifica individuale del logo | Evidenza granulare associata all’offerta |
| Evidenze della scheda ministeriale | Tracciare il riscontro della scheda e del dominio finale | Esito, riferimento alla scheda, dominio verificato, esecuzione e scadenza UTC | Registro del Ministero e riscontro offline del collegamento | Media | Visualizza il solo esito aggregato sul dominio | Evidenza granulare associata all’offerta |
| Motivi strutturati di esclusione | Distinguere mancanze, pendenti, esiti negativi e revoche | Codice stabile, motivazione, data UTC e identificativo offerta | Pipeline di verifica e pubblicazione | Media | Usa esiti osservabili e una categoria generica per il resto | Vista o lettura aggregata delle decisioni offline |
| Ultimo ciclo offline | Mostrare quando la pipeline ha finito di aggiornare l’indice | Timestamp UTC, esito e identificativo del ciclo | Esecuzione della pipeline offline | Media | Mostra ultima acquisizione, ultimo controllo e ultima pubblicazione | Metadati dei cicli offline |
| Provenienza e aggiornamento dei dataset | Capire quale snapshot alimenta il risultato | Dataset, URL, versione o hash, date di pubblicazione e acquisizione quando disponibili | AIFA e Ministero della Salute | Media | Espone fonte e timestamp disponibili per record | Metadati per dataset e riferimenti per record |
| Copertura della pipeline | Misurare l’avanzamento con denominatori espliciti | Conteggi per fase, perimetro di riferimento e timestamp UTC | Metriche prodotte dalla pipeline offline | Media | Misura gli AIC con offerte consultabili diviso gli AIC in catalogo | Vista aggregata per ciclo |

Un controllo aggregato resta un unico esito. Qualunque estensione dei controlli
obbligatori richiede un accordo su schema, fingerprint, pubblicazione e lettura.
L’eventuale ordinamento per prezzo resta una scelta da concordare nell’ambito
delle regole di presentazione del progetto.

## Consegna del file SQLite

1. Ricevere dal Computer 1 un file coerente con lo schema v1, completo e
   accessibile in lettura, con i record della modalità reale.
2. Eseguire `python -m scripts.smoke_search --mode real --db <percorso>`.
   Con `--aic` si può provare una confezione nota. Lo smoke test non inizializza,
   migra o popola il file.
3. Impostare `PHARMASAFE_MODE=real` e `PHARMASAFE_DB`, poi avviare Streamlit e
   verificare un risultato consultabile, un caso senza offerte e la dashboard.
