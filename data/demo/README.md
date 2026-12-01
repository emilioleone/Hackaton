# Dataset esclusivamente simulato

Nomi, AIC, principi attivi, prezzi, venditori, autorizzazioni ed evidenze sono inventati.
I domini `.invalid` non sono sorgenti da contattare. Non usare queste fixture per
assumere, dimostrare o verificare la legittimità di alcun prodotto o sito reale.

`fixtures.json` è il contratto condiviso v1: 3 confezioni, 3 ingredienti, 2 venditori,
4 offerte e scenari di verifica. `demo-pass` è l'unica offerta pubblicabile;
`demo-uncertain`, `demo-missing` e `demo-ineligible` devono rimanere escluse.
Le due confezioni DemoCalma permettono di sviluppare la disambiguazione.

`src.demo.seed_demo()` genera solo per queste fixture evidenze simulate con validità
di 24 ore dall'esecuzione, fingerprint del contesto corrente e flag simulato. Non è
un verificatore documentale. Usa esclusivamente un database dedicato alla demo.
