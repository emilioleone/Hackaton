# Fixture dei test AIFA

`aifa_confezioni_excerpt.csv` e `aifa_pa_excerpt.csv` sono piccoli estratti reali
copiati senza modificare i campi dallo snapshot ufficiale
`20261201T133936832701Z_9e96019f`, acquisito il 1 dicembre 2026:

- confezioni_fornitura.csv: SHA-256 `cc02b7abd3fea7b370cfa3e46fc852bf495538909db7d5225b7a8242edbca890`;
- PA_confezioni.csv: SHA-256 `0bf6ce8fdba6722a65a2d00efe96ddc7af7e65b429244abee9c53c48951613bd`.

Fonti: https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv e
https://drive.aifa.gov.it/farmaci/PA_confezioni.csv.

Servono esclusivamente a test isolati in directory temporanee: non sostituiscono
gli originali e non sono usati per generare il database o i report reali.
I manifest dei test dichiarano esplicitamente `test_only_excerpt=true`.
Gli eventuali venditori/offerte dei test sono inventati, locali ai test e mai
inseriti nel database reale. `schema_v1.sql` conserva il DDL originale per
verificare la migrazione, non un dataset dimostrativo.
