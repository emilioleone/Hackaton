"""Profilo riproducibile degli snapshot AIFA ufficiali, senza importare in SQLite."""

import argparse
import json
import re
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import pandas as pd

from src.ingestion.aifa_files import (
    REFERENCE_URL, REQUIRED_COLUMNS, SOURCES, profile_frame, read_csv_strings, sha256_file,
)

KEY = "CODICE_AIC"
INGREDIENT = "PRINCIPIO_ATTIVO"
ANAG = "confezioni_fornitura"
PA = "PA_confezioni"


def display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def md_table(headers, rows) -> str:
    def cell(value):
        value = str(value).replace("\r", " ").replace("\n", " ").replace("|", "\\|")
        return value if value.strip() else "(vuoto)"

    return "\n".join([
        "| " + " | ".join(map(cell, headers)) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *("| " + " | ".join(map(cell, row)) + " |" for row in rows),
    ])


def distribution(series: pd.Series) -> list[dict]:
    return [{"value": str(v), "count": int(n)} for v, n in series.value_counts(dropna=False).items()]


def key_stats(frame: pd.DataFrame, keys: list[str]) -> dict:
    missing = frame[keys].apply(lambda s: s.str.strip().eq("")).any(axis=1)
    return {
        "columns": keys, "rows_with_missing_key": int(missing.sum()),
        "duplicate_excess_rows": int(frame.duplicated(keys).sum()),
        "rows_in_duplicate_groups": int(frame.duplicated(keys, keep=False).sum()),
        "candidate_key": bool(not missing.any() and not frame.duplicated(keys).any()),
    }


def relation_profile(left: pd.DataFrame, right: pd.DataFrame) -> dict:
    l = left[KEY].value_counts()
    r = right[KEY].value_counts()
    common = l.index.intersection(r.index)
    if l.loc[common].max() == 1:
        cardinality = "1:1" if r.loc[common].max() == 1 else "1:N"
    else:
        cardinality = "N:1" if r.loc[common].max() == 1 else "N:M"
    right_matched = right[KEY].isin(common)
    return {
        "common_columns": sorted(set(left.columns) & set(right.columns)),
        "join_key": KEY, "left_distinct_keys": len(l), "right_distinct_keys": len(r),
        "common_distinct_keys": len(common),
        "left_only_distinct_keys": len(l.index.difference(r.index)),
        "right_only_distinct_keys": len(r.index.difference(l.index)),
        "right_matched_rows": int(right_matched.sum()),
        "right_unmatched_rows": int((~right_matched).sum()),
        "inner_join_rows": int((l.loc[common] * r.loc[common]).sum()),
        "cardinality_on_common_keys": cardinality,
        "max_right_rows_per_common_key": int(r.loc[common].max()),
        "right_rows_per_common_key_distribution": [
            {"ingredient_rows": int(v), "packages": int(n)}
            for v, n in r.loc[common].value_counts().sort_index().items()
        ],
        "left_key_unique": bool(l.max() == 1),
        "right_key_unique": bool(r.max() == 1),
    }


def example_table(frame: pd.DataFrame) -> str:
    columns = ["CODICE_AIC", "DENOMINAZIONE", "PRINCIPIO_ATTIVO", "QUANTITA",
               "UNITA_MISURA", "FORMA", "DESCRIZIONE", "FORNITURA", "STATO_AMMINISTRATIVO"]
    return md_table(columns, frame.reindex(columns=columns, fill_value="").fillna("").itertuples(index=False, name=None))


def inspect_aifa(raw_dir: Path, output_dir: Path, report_path: Path) -> dict:
    """Analisi locale vincolata al manifest; abortisce se gli hash non coincidono."""
    raw_dir = raw_dir.resolve()
    output_dir = output_dir.resolve()
    report_path = report_path.resolve()
    if output_dir == raw_dir or raw_dir in output_dir.parents or raw_dir in report_path.parents:
        raise ValueError("Output elaborati e report devono essere esterni alla directory raw")
    manifest = json.loads((raw_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("is_simulated") is not False:
        raise ValueError("Manifest non identificato come dati ufficiali non simulati")
    snapshot_id = manifest["snapshot_id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", snapshot_id):
        raise ValueError("snapshot_id non valido")
    destination = output_dir / snapshot_id
    frames, formats, profiles = {}, {}, {}
    # Verifica entrambi gli originali prima di produrre output.
    for name in SOURCES:
        entry = manifest["files"][name]
        if entry["source_url"] != SOURCES[name]:
            raise ValueError(f"Fonte inattesa per {name}")
        path = (raw_dir / entry["path"]).resolve()
        if raw_dir not in path.parents:
            raise ValueError("Percorso originale esterno alla directory raw")
        if path.stat().st_size != entry["size_bytes"] or sha256_file(path) != entry["sha256"]:
            raise ValueError(f"Integrità dello snapshot non valida: {name}")
        frame, fmt = read_csv_strings(path)
        if not REQUIRED_COLUMNS[name] <= set(frame.columns):
            raise ValueError(f"Schema AIFA non supportato: {name}")
        frames[name], formats[name] = frame, fmt
        profiles[name] = profile_frame(frame)
    destination.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frequencies = destination / "value_counts" / name
        frequencies.mkdir(parents=True, exist_ok=True)
        for column in frame:
            if not re.fullmatch(r"[A-Za-z0-9_]+", column):
                raise ValueError(f"Nome colonna non supportato per export: {column}")
            counts = frame[column].value_counts(dropna=False).rename_axis("value").reset_index(name="count")
            counts.to_csv(frequencies / (column + ".csv"), index=False, encoding="utf-8")
            profiles[name]["columns"][column]["frequency_file"] = f"value_counts/{name}/{column}.csv"
        profiles[name]["aic"] = {
            "invalid_9_digit_rows": int((~frame[KEY].str.fullmatch(r"[0-9]{9}")).sum()),
            "leading_zero_rows": int(frame[KEY].str.startswith("0").sum()),
            "length_distribution": {str(v): int(n) for v, n in frame[KEY].str.len().value_counts().items()},
        }
        profiles[name]["observed_placeholder_tokens"] = {
            column: {token: int(frame[column].eq(token).sum()) for token in ("N.D.", "Non nota", "NULL", "NA", "N/A", "-")
                     if frame[column].eq(token).any()}
            for column in frame if any(frame[column].eq(t).any() for t in ("N.D.", "Non nota", "NULL", "NA", "N/A", "-"))
        }

    left, right = frames[ANAG], frames[PA]
    relation = relation_profile(left, right)
    candidate_sets = {ANAG: [[KEY], ["COD_FARMACO", "COD_CONFEZIONE"]], PA: []}
    # Cerca tutte le combinazioni minime nel dataset PA, che ha solo quattro colonne.
    for size in range(1, len(right.columns) + 1):
        for keys in combinations(right.columns, size):
            if not any(set(previous) <= set(keys) for previous in candidate_sets[PA]):
                if key_stats(right, list(keys))["candidate_key"]:
                    candidate_sets[PA].append(list(keys))
    tested_keys = {
        ANAG: [key_stats(left, keys) for keys in candidate_sets[ANAG] if set(keys) <= set(left)],
        PA: [key_stats(right, keys) for keys in ([KEY], [KEY, INGREDIENT], list(right.columns))],
    }
    pair_collisions = right[right.duplicated([KEY, INGREDIENT], keep=False)].sort_values([KEY, INGREDIENT])
    pair_collisions.to_csv(destination / "ingredient_key_collisions.csv", index=False)
    matched_pair_collisions = pair_collisions[pair_collisions[KEY].isin(left[KEY])]
    if {"COD_FARMACO", "COD_CONFEZIONE"} <= set(left):
        relation["aic_equals_drug_plus_package_rows"] = int(left[KEY].eq(left.COD_FARMACO + left.COD_CONFEZIONE).sum())
    relation["ingredient_pair_duplicate_groups"] = len(pair_collisions[[KEY, INGREDIENT]].drop_duplicates())
    relation["ingredient_pair_collision_rows_in_anagrafica"] = len(matched_pair_collisions)

    tach_mask = left.DENOMINAZIONE.str.contains("tachipirina", case=False, regex=False)
    tach_raw = left[tach_mask].sort_values(KEY)
    tach = tach_raw.merge(right, on=KEY, how="left", validate="one_to_many" if relation["left_key_unique"] else "many_to_many")
    tach.to_csv(destination / "tachipirina_all.csv", index=False, encoding="utf-8")
    exact_pa = right[INGREDIENT].str.strip().str.casefold().eq("paracetamolo")
    contains_pa = right[INGREDIENT].str.contains("paracetamolo", case=False, regex=False)
    pa_raw = right[contains_pa].sort_values([KEY, INGREDIENT])
    pa_examples = pa_raw.merge(left, on=KEY, how="left", indicator="anagrafica_match",
                              validate="many_to_one" if relation["left_key_unique"] else "many_to_many")
    pa_examples.to_csv(destination / "paracetamolo_all.csv", index=False, encoding="utf-8")
    pa_assoc = left.PA_ASSOCIATI.str.contains("paracetamolo", case=False, regex=False)
    examples = {
        "tachipirina_packages_contains": len(tach_raw),
        "tachipirina_exact_name_packages": int(left.DENOMINAZIONE.str.casefold().eq("tachipirina").sum()),
        "tachipirina_joined_rows": len(tach),
        "tachipirina_missing_quantity_rows": int(tach.QUANTITA.fillna("").str.strip().eq("").sum()),
        "tachipirina_missing_unit_rows": int(tach.UNITA_MISURA.fillna("").str.strip().eq("").sum()),
        "tachipirina_names": distribution(tach_raw.DENOMINAZIONE),
        "paracetamolo_exact_ingredient_rows": int(exact_pa.sum()),
        "paracetamolo_exact_distinct_aic": int(right.loc[exact_pa, KEY].nunique()),
        "paracetamolo_exact_matched_anagrafica_aic": int(right.loc[exact_pa & right[KEY].isin(left[KEY]), KEY].nunique()),
        "paracetamolo_contains_ingredient_rows": len(pa_raw),
        "paracetamolo_contains_distinct_aic": int(pa_raw[KEY].nunique()),
        "paracetamolo_contains_matched_anagrafica_rows": int(pa_examples.anagrafica_match.eq("both").sum()),
        "paracetamolo_contains_matched_anagrafica_aic": int(pa_examples.loc[pa_examples.anagrafica_match.eq("both"), KEY].nunique()),
        "paracetamolo_pa_associati_packages": int(pa_assoc.sum()),
        "paracetamolo_detailed_ingredient_names": distribution(pa_raw[INGREDIENT]),
        "paracetamolo_anagrafica_without_pa_match_aic": sorted(set(left.loc[pa_assoc, KEY]) - set(pa_raw[KEY])),
        "paracetamolo_pa_match_without_compact_text_aic": sorted((set(pa_raw[KEY]) & set(left[KEY])) - set(left.loc[pa_assoc, KEY])),
    }
    distributions = {c: distribution(left[c]) for c in ("FORNITURA", "STATO_AMMINISTRATIVO") if c in left}
    profile = {
        "schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(),
        "snapshot_id": snapshot_id, "is_simulated": False,
        "download_manifest": manifest, "datasets": profiles, "formats": formats,
        "tested_keys": tested_keys, "minimal_nonmissing_candidate_keys": candidate_sets,
        "relation": relation, "examples": examples, "distributions": distributions,
    }
    (destination / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    render_report(profile, tach, pa_examples, pair_collisions, destination, report_path)
    return profile


def render_report(profile, tach, pa_examples, pair_collisions, destination, report_path):
    relation, examples = profile["relation"], profile["examples"]
    sections = [
        "# PharmaSafe — profilo reale dei dati AIFA",
        f"Generato {profile['generated_at']} (UTC). Snapshot `{profile['snapshot_id']}`. **Dati ufficiali, non sintetici.**",
        f"Fonte istituzionale: [Liste dei farmaci AIFA]({REFERENCE_URL}). La sezione Anagrafica presenta i dati come provvisori e descrittivi; la data di acquisizione non prova la data di efficacia dei singoli record.",
        "Analisi esclusivamente esplorativa: nessuna importazione in SQLite, nessuna classificazione di vendibilità online, nessun accesso a farmacie o stampati FI/RCP.",
        "## Metodo e riproducibilità",
        "Originali immutabili sotto `data/raw/aifa/snapshots/`, manifest atomico `data/raw/aifa/manifest.json`. Integrità SHA-256 e dimensione verificate prima dell'analisi. Tutte le colonne lette da Pandas come stringhe, con inferenza NA disabilitata. Gli AIC non sono convertiti in numeri né completati con zeri inventati.",
        "Mancante = stringa vuota o composta soltanto da spazi. Token testuali come `N.D.` e `Non nota` sono conteggiati separatamente e non interpretati normativamente. Distinti e duplicati sono calcolati sui valori originali; trim/casefold si applicano soltanto ai filtri esplorativi.",
        f"Risultati completi locali: `{display_path(destination)}`. `profile.json` contiene statistiche e provenienza; `value_counts/<dataset>/<colonna>.csv` contiene tutti i valori distinti e frequenze, inclusi vuoti. `tachipirina_all.csv`, `paracetamolo_all.csv`, `ingredient_key_collisions.csv` conservano gli estratti reali. CSV originali ed elaborati sono esclusi da Git.",
        "## Descrizione e dimensioni dei file",
    ]
    rows = []
    for name, entry in profile["download_manifest"]["files"].items():
        fmt = profile["formats"][name]
        p = profile["datasets"][name]
        rows.append((name + ".csv", entry["size_bytes"], p["rows"], p["column_count"], repr(fmt["delimiter"])))
    sections.append(md_table(["File", "Byte originali", "Righe dati", "Colonne", "Delimitatore"], rows))
    for name, entry in profile["download_manifest"]["files"].items():
        fmt = profile["formats"][name]
        sections.extend([
            f"### {name}.csv",
            f"URL: [{entry['filename']}]({entry['source_url']}). Download UTC: `{entry['downloaded_at']}`. Content-Type: `{entry['content_type']}`; Last-Modified HTTP: `{entry['last_modified']}` (metadato del server, non data di aggiornamento di ciascun record).",
            f"SHA-256: `{entry['sha256']}`. File: `{entry['path']}` rispetto a `data/raw/aifa/`.",
            f"Decodifica utilizzata: `{fmt['encoding']}`. BOM UTF-8: `{fmt['utf8_bom']}`. {fmt['encoding_note']} Codifiche provate compatibili: {', '.join(fmt['encoding_compatible'])}.",
            "Nomi esatti delle colonne e qualità:",
            md_table(["Colonna", "Mancanti", "Distinti non vuoti", "Valori con spazi esterni", "Chiave singola candidata"],
                     [(c, s["missing"], s["distinct_nonempty"], s["whitespace_values"], s["candidate_primary_key"])
                      for c, s in profile["datasets"][name]["columns"].items()]),
            f"Duplicati esatti oltre la prima occorrenza: **{profile['datasets'][name]['exact_duplicate_rows']}**. AIC non conformi a 9 cifre: **{profile['datasets'][name]['aic']['invalid_9_digit_rows']}**; righe con AIC che inizia per zero: **{profile['datasets'][name]['aic']['leading_zero_rows']}**.",
            "Token osservati (distinti dai campi vuoti): " + json.dumps(profile["datasets"][name]["observed_placeholder_tokens"], ensure_ascii=False) + ".",
        ])
    sections.extend(["## Regimi di fornitura e stati amministrativi", "Valori letterali completi presenti nello snapshot, senza ricodifiche in sigle o conclusioni sulla vendita online. Frequenze riferite alle righe dell'anagrafica, non al numero di marchi."])
    for column, counts in profile["distributions"].items():
        sections.extend([f"### {column}", md_table(["Valore originale", "Frequenza"], [(v["value"], v["count"]) for v in counts])])
    sections.extend([
        "## Chiavi e relazione tra i dataset",
        f"Colonne comuni esatte: `{', '.join(relation['common_columns'])}`. Join proposto: **`CODICE_AIC` = `CODICE_AIC`**, senza conversione numerica.",
        md_table(["Verifica", "Valore"], [(k, v) for k, v in relation.items() if not isinstance(v, (list, dict))]),
        "Chiavi testate (la candidatura richiede unicità e assenza di vuoti):",
        md_table(["Dataset", "Colonne", "Righe chiave mancante", "Duplicati oltre il primo", "Righe in gruppi duplicati", "Candidata"],
                 [(name, " + ".join(s["columns"]), s["rows_with_missing_key"], s["duplicate_excess_rows"], s["rows_in_duplicate_groups"], s["candidate_key"])
                  for name, stats in profile["tested_keys"].items() for s in stats]),
        "Combinazioni minime candidate senza valori mancanti nel PA: " + json.dumps(profile["minimal_nonmissing_candidate_keys"][PA], ensure_ascii=False) + ". Una combinazione univoca osservata non è una garanzia di chiave stabile della fonte.",
        f"Cardinalità sul dominio comune: **{relation['cardinality_on_common_keys']}** da confezioni a righe PA. I **{relation['right_only_distinct_keys']} AIC** presenti soltanto nel PA non hanno nome/stato nell'anagrafica scaricata: non vengono classificati come revocati, sospesi o commercializzati per deduzione.",
        md_table(["Righe PA per confezione comune", "Numero confezioni"], [(v["ingredient_rows"], v["packages"]) for v in relation["right_rows_per_common_key_distribution"]]),
        "### Collisioni rispetto alla chiave SQLite degli ingredienti",
        f"La coppia `(CODICE_AIC, PRINCIPIO_ATTIVO)` non è univoca: **{relation['ingredient_pair_duplicate_groups']} gruppi**; righe coinvolte relative ad AIC dell'anagrafica: **{relation['ingredient_pair_collision_rows_in_anagrafica']}**. Lo schema condiviso usa `(drug_aic, ingredient)` come chiave: un upsert diretto perderebbe quantità/unità alternative. Non è stato eseguito alcun import o deduplicazione automatica.",
        md_table(list(pair_collisions.columns), pair_collisions.head(12).itertuples(index=False, name=None)),
        "## Variabili rilevanti e proposta di mapping, senza importazione",
        md_table(["Informazione / destinazione", "Colonna reale", "Proposta e limiti"], [
            ("Drug.aic / drugs.aic", "CODICE_AIC", "Stringa esatta di 9 cifre; chiave candidata dell'anagrafica."),
            ("Drug.commercial_name", "DENOMINAZIONE", "Nome commerciale; non identifica da solo una confezione."),
            ("Drug.formulation", "FORMA", "Forma farmaceutica; Non nota va gestito come informazione incerta."),
            ("Drug.package", "DESCRIZIONE", "Descrizione testuale completa, include spesso dosaggio e contenuto. Nessuna colonna separata per numero pezzi/volume."),
            ("Drug.dosage / DrugIngredient.strength", "QUANTITA + UNITA_MISURA (PA)", "Composizione da progettare per ciascun ingrediente; molti vuoti/token. La descrizione non va parsata senza regole e test specifici."),
            ("DrugIngredient.ingredient", "PRINCIPIO_ATTIVO (PA)", "Relazione 1:N; conservare righe originali, gestire collisioni della chiave condivisa prima dell'import."),
            ("Principio attivo compatto", "PA_ASSOCIATI", "Testo aggregato dell'anagrafica; non sostituisce le righe PA strutturate."),
            ("Regime di fornitura", "FORNITURA", "Non esiste un campo dedicato nel modello attuale; conservare come metadato sorgente in futuro."),
            ("Stato amministrativo", "STATO_AMMINISTRATIVO", "Campo reale da conservare; nessun campo dedicato nello schema condiviso attuale."),
            ("Titolare AIC", "CODICE_DITTA + RAGIONE_SOCIALE", "Identità aziendale nell'anagrafica; non equivale a Seller, farmacia o venditore autorizzato."),
            ("Drug.source_url / source_retrieved_at", "Manifest: source_url / downloaded_at", "Provenienza dello snapshot; distinguere da eventuale data di efficacia del record."),
            ("Drug.online_sale_allowed", "Nessuna colonna diretta", "Mantenere None: regime/stato da soli non sono evidenza sufficiente per classificare la vendita online."),
            ("Drug.is_simulated", "Origine ufficiale documentata dal manifest", "False per questi dati reali; non mescolare con fixture demo."),
            ("Metadati aggiuntivi", "TIPO_PROCEDURA, CODICE_ATC, LINK_FI, LINK_RCP, COD_FARMACO, COD_CONFEZIONE", "Campi reali senza destinazione dedicata nel modello attuale; preservare gli originali e concordare eventuale estensione futura."),
        ]),
        "## Tutte le confezioni associate a Tachipirina",
        f"Filtro letterale case-insensitive `DENOMINAZIONE` contiene `tachipirina`: **{examples['tachipirina_packages_contains']} confezioni**, delle quali **{examples['tachipirina_exact_name_packages']}** con nome esattamente `TACHIPIRINA`. Il filtro più ampio include le varianti di marchio elencate sotto, senza equipararle alla denominazione esatta.",
        md_table(["Denominazione originale", "Confezioni"], [(v["value"], v["count"]) for v in examples["tachipirina_names"]]),
        "Tabella completa dopo join per AIC. Una confezione con più principi attivi può occupare più righe. Quantità e unità sono quelle letterali del PA, senza inferenza di dose per somministrazione.",
        f"Per queste confezioni, QUANTITA è vuota in **{examples['tachipirina_missing_quantity_rows']} righe** e UNITA_MISURA in **{examples['tachipirina_missing_unit_rows']}**. Il dosaggio eventualmente leggibile in DESCRIZIONE resta testo sorgente: non viene inventato un dosaggio strutturato per riempire il PA.",
        example_table(tach),
        "## Ricerca esplorativa per paracetamolo",
        md_table(["Metrica", "Risultato"], [(k, v) for k, v in examples.items() if k.startswith("paracetamolo") and not isinstance(v, (list, dict))]),
        "Il confronto esatto usa trim/casefold; il confronto contains conserva anche eventuali denominazioni più estese. Esportazione completa in `paracetamolo_all.csv`, incluse le righe PA senza corrispondenza nell'anagrafica (colonna anagrafica_match). Non vengono inventati nomi per questi AIC.",
        md_table(["PRINCIPIO_ATTIVO corrispondente", "Righe"], [(v["value"], v["count"]) for v in examples["paracetamolo_detailed_ingredient_names"]]),
        f"Differenze tra ricerca nel PA dettagliato e PA_ASSOCIATI: AIC nel testo compatto ma senza match PA **{len(examples['paracetamolo_anagrafica_without_pa_match_aic'])}**; AIC comuni con match PA ma senza match compatto **{len(examples['paracetamolo_pa_match_without_compact_text_aic'])}**. Gli elenchi sono conservati nel profilo JSON.",
        "Esempi reali: prime 20 righe con nome disponibile, ordinate per AIC; tutte le righe sono nell'export locale.",
        example_table(pa_examples[pa_examples.anagrafica_match.eq("both")].head(20)),
        "## Criticità e informazioni mancanti",
        "- I due file hanno domini AIC differenti: il PA non va trattato come tabella già filtrata alla sola anagrafica corrente. L'assenza nell'altro file non documenta il motivo amministrativo.",
        "- Quantità e unità mancanti, token N.D./Non nota, spazi esterni e collisioni degli ingredienti impediscono un mapping automatico senza perdita. Non usare zeri/valori predefiniti per colmare dati mancanti.",
        "- PRINCIPIO_ATTIVO contiene anche descrizioni composite con slash, visibili nella ricerca paracetamolo. Una riga PA non garantisce quindi in ogni caso un singolo ingrediente già normalizzato: nessuna suddivisione automatica è stata applicata.",
        "- Non esistono colonne autonome per dosaggio complessivo, dimensione numerica della confezione o vendibilità online. DESCRIZIONE combina informazioni non ancora normalizzate.",
        "- Lo schema Drug richiede dosage, formulation e package non vuoti: record incompleti dovranno essere messi in quarantena o gestiti con un'estensione condivisa, senza fabbricare valori. La chiave degli ingredienti richiede una decisione condivisa prima dell'import definitivo.",
        "- L'anagrafica non è un registro dei venditori e non contiene offerte, prezzi, disponibilità o autorizzazioni delle farmacie. Nessuna di queste informazioni è ricavata per deduzione.",
        "- L'encoding originale è ambiguo per file solo ASCII; si documenta una decodifica compatibile anziché attribuire con certezza una codifica non dichiarata. Gli hash identificano esattamente i byte analizzati.",
        "- La pagina istituzionale descrive anche informazioni generali del catalogo, ma l'analisi usa soltanto le colonne realmente presenti in questi due CSV. Timestamp del download e intestazioni HTTP non dimostrano freschezza documentale di ogni riga.",
        "- L'atomicità dello snapshot è locale: i due file vengono scaricati in richieste separate e la fonte non fornisce qui un identificatore comune di versione che ne dimostri l'aggiornamento nello stesso istante.",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = report_path.with_suffix(".md.tmp")
    temporary.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    temporary.replace(report_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/aifa"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/aifa"))
    parser.add_argument("--report", type=Path, default=Path("reports/aifa_data_profile.md"))
    args = parser.parse_args()
    try:
        profile = inspect_aifa(args.raw_dir, args.output_dir, args.report)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Analisi AIFA fallita: {exc}\n")
    for name, data in profile["datasets"].items():
        print(f"{name}: {data['rows']} righe x {data['column_count']} colonne; duplicati esatti {data['exact_duplicate_rows']}")
        print("Colonne:", ", ".join(data["columns"]))
    print("Relazione:", json.dumps(profile["relation"], ensure_ascii=False))
    print("Esempi:", json.dumps(profile["examples"], ensure_ascii=False))
    print(f"Report: {args.report}")


if __name__ == "__main__":
    main()
