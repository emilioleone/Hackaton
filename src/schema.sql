-- Schema v2. Contratto e migrazione: docs/database_contract.md.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS aifa_snapshots (
    snapshot_id TEXT PRIMARY KEY, download_manifest_json TEXT NOT NULL,
    imported_at TEXT NOT NULL, importer_version TEXT NOT NULL, code_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drugs (
    aic TEXT PRIMARY KEY CHECK(length(aic)=9 AND aic NOT GLOB '*[^0-9]*'),
    commercial_name TEXT NOT NULL, dosage TEXT,
    formulation TEXT, package TEXT,
    online_sale_allowed INTEGER CHECK(online_sale_allowed IN (0,1)),
    source_url TEXT NOT NULL, source_retrieved_at TEXT NOT NULL,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1)),
    normalized_name TEXT, dosage_text TEXT, dosage_value REAL, dosage_unit TEXT,
    pharmaceutical_form TEXT, package_size REAL, package_unit TEXT,
    parsing_status TEXT, parsing_notes TEXT,
    supply_regime_raw TEXT, supply_regime TEXT NOT NULL DEFAULT 'UNKNOWN'
      CHECK(supply_regime IN ('OTC','SOP','RR','RNR','RMR','RRL','RNRL','OSP','USPL','UNKNOWN')),
    administrative_status_raw TEXT, administrative_status TEXT NOT NULL DEFAULT 'UNKNOWN'
      CHECK(administrative_status IN ('Autorizzata','Sospesa','UNKNOWN')),
    online_eligibility TEXT NOT NULL DEFAULT 'UNKNOWN'
      CHECK(online_eligibility IN ('ELIGIBLE','NOT_ELIGIBLE','UNKNOWN')),
    source_snapshot_id TEXT REFERENCES aifa_snapshots(snapshot_id), source_row INTEGER,
    catalog_active INTEGER NOT NULL DEFAULT 1 CHECK(catalog_active IN (0,1))
);
CREATE TABLE IF NOT EXISTS drug_ingredients (
    id INTEGER PRIMARY KEY,
    drug_aic TEXT NOT NULL REFERENCES drugs(aic),
    ingredient TEXT NOT NULL, strength TEXT,
    ingredient_normalized TEXT, quantity TEXT, unit TEXT,
    source_snapshot_id TEXT REFERENCES aifa_snapshots(snapshot_id), source_row INTEGER,
    UNIQUE(source_snapshot_id,source_row)
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_ingredients_manual ON drug_ingredients(drug_aic,ingredient)
    WHERE source_snapshot_id IS NULL;
CREATE INDEX IF NOT EXISTS ix_ingredients_drug ON drug_ingredients(drug_aic,ingredient);
CREATE INDEX IF NOT EXISTS ix_ingredients_name ON drug_ingredients(ingredient);
CREATE INDEX IF NOT EXISTS ix_ingredients_normalized ON drug_ingredients(ingredient_normalized,drug_aic);
CREATE INDEX IF NOT EXISTS ix_drugs_name ON drugs(commercial_name);
CREATE INDEX IF NOT EXISTS ix_drugs_normalized ON drugs(normalized_name);
CREATE INDEX IF NOT EXISTS ix_drugs_supply ON drugs(supply_regime);
CREATE INDEX IF NOT EXISTS ix_drugs_eligibility ON drugs(online_eligibility,catalog_active);
CREATE TABLE IF NOT EXISTS aifa_drugs_raw (
    snapshot_id TEXT NOT NULL REFERENCES aifa_snapshots(snapshot_id), source_row INTEGER NOT NULL,
    aic TEXT NOT NULL, raw_json TEXT NOT NULL, PRIMARY KEY(snapshot_id,source_row)
);
CREATE TABLE IF NOT EXISTS aifa_pa_raw (
    snapshot_id TEXT NOT NULL REFERENCES aifa_snapshots(snapshot_id), source_row INTEGER NOT NULL,
    aic TEXT NOT NULL, ingredient TEXT, quantity TEXT, unit TEXT,
    matched INTEGER NOT NULL CHECK(matched IN (0,1)), raw_json TEXT NOT NULL,
    PRIMARY KEY(snapshot_id,source_row)
);
CREATE INDEX IF NOT EXISTS ix_aifa_pa_reconciliation ON aifa_pa_raw(snapshot_id,matched,aic);
CREATE TABLE IF NOT EXISTS aifa_build (
    id INTEGER PRIMARY KEY CHECK(id=1), snapshot_id TEXT NOT NULL REFERENCES aifa_snapshots(snapshot_id),
    built_at TEXT NOT NULL, importer_version TEXT NOT NULL, code_hash TEXT NOT NULL, summary_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sellers (
    seller_id TEXT PRIMARY KEY, name TEXT NOT NULL, domain TEXT NOT NULL,
    authorization_reference TEXT,
    authorized INTEGER CHECK(authorized IN (0,1)),
    source_url TEXT NOT NULL, source_retrieved_at TEXT NOT NULL,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1))
);
CREATE TABLE IF NOT EXISTS raw_offers (
    offer_id TEXT PRIMARY KEY, drug_aic TEXT NOT NULL REFERENCES drugs(aic),
    seller_id TEXT NOT NULL REFERENCES sellers(seller_id),
    url TEXT NOT NULL, title TEXT NOT NULL,
    price_cents INTEGER CHECK(price_cents >= 0), currency TEXT NOT NULL,
    available INTEGER CHECK(available IN (0,1)), captured_at TEXT NOT NULL,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1))
);
CREATE TABLE IF NOT EXISTS verification_log (
    id INTEGER PRIMARY KEY,
    offer_id TEXT NOT NULL REFERENCES raw_offers(offer_id),
    check_name TEXT NOT NULL CHECK(check_name IN (
        'seller_authorization','domain_match','drug_identity',
        'online_sale_eligibility','offer_consistency')),
    status TEXT NOT NULL CHECK(status IN ('pass','fail','uncertain')),
    subject_hash TEXT NOT NULL CHECK(length(subject_hash)=64),
    evidence_reference TEXT NOT NULL CHECK(length(trim(evidence_reference))>0),
    details TEXT NOT NULL CHECK(length(trim(details))>0),
    checked_at TEXT NOT NULL, valid_until TEXT NOT NULL CHECK(valid_until>checked_at),
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1))
);
CREATE INDEX IF NOT EXISTS ix_checks_offer ON verification_log(offer_id, check_name, id);
CREATE INDEX IF NOT EXISTS ix_raw_drug ON raw_offers(drug_aic);
CREATE TABLE IF NOT EXISTS verified_index (
    offer_id TEXT PRIMARY KEY REFERENCES raw_offers(offer_id),
    subject_hash TEXT NOT NULL, verified_at TEXT NOT NULL, expires_at TEXT NOT NULL
);

-- FTS contiene il catalogo dei medicinali, mai offerte non verificate.
CREATE VIRTUAL TABLE IF NOT EXISTS drugs_fts USING fts5(
    aic UNINDEXED, commercial_name, dosage, formulation, package, ingredients,
    tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS drugs_fts_insert AFTER INSERT ON drugs BEGIN
    INSERT INTO drugs_fts VALUES(new.aic,new.commercial_name,new.dosage,new.formulation,new.package,'');
END;
CREATE TRIGGER IF NOT EXISTS drugs_fts_update AFTER UPDATE ON drugs BEGIN
    DELETE FROM drugs_fts WHERE aic=old.aic;
    INSERT INTO drugs_fts SELECT new.aic,new.commercial_name,new.dosage,new.formulation,new.package,
        coalesce((SELECT group_concat(ingredient,' ') FROM drug_ingredients WHERE drug_aic=new.aic),'');
    DELETE FROM verified_index WHERE offer_id IN (SELECT offer_id FROM raw_offers WHERE drug_aic=old.aic);
END;
CREATE TRIGGER IF NOT EXISTS drugs_fts_delete AFTER DELETE ON drugs BEGIN
    DELETE FROM drugs_fts WHERE aic=old.aic;
END;
CREATE TRIGGER IF NOT EXISTS ingredient_insert AFTER INSERT ON drug_ingredients BEGIN
    UPDATE drugs_fts SET ingredients=(SELECT group_concat(ingredient,' ') FROM drug_ingredients WHERE drug_aic=new.drug_aic) WHERE aic=new.drug_aic;
    DELETE FROM verified_index WHERE offer_id IN (SELECT offer_id FROM raw_offers WHERE drug_aic=new.drug_aic);
END;
CREATE TRIGGER IF NOT EXISTS ingredient_delete AFTER DELETE ON drug_ingredients BEGIN
    UPDATE drugs_fts SET ingredients=coalesce((SELECT group_concat(ingredient,' ') FROM drug_ingredients WHERE drug_aic=old.drug_aic),'') WHERE aic=old.drug_aic;
    DELETE FROM verified_index WHERE offer_id IN (SELECT offer_id FROM raw_offers WHERE drug_aic=old.drug_aic);
END;
CREATE TRIGGER IF NOT EXISTS ingredient_update AFTER UPDATE ON drug_ingredients BEGIN
    UPDATE drugs_fts SET ingredients=coalesce((SELECT group_concat(ingredient,' ') FROM drug_ingredients WHERE drug_aic=old.drug_aic),'') WHERE aic=old.drug_aic;
    UPDATE drugs_fts SET ingredients=coalesce((SELECT group_concat(ingredient,' ') FROM drug_ingredients WHERE drug_aic=new.drug_aic),'') WHERE aic=new.drug_aic;
    DELETE FROM verified_index WHERE offer_id IN (SELECT offer_id FROM raw_offers WHERE drug_aic IN (old.drug_aic,new.drug_aic));
END;
CREATE TRIGGER IF NOT EXISTS seller_update AFTER UPDATE ON sellers BEGIN
    DELETE FROM verified_index WHERE offer_id IN (SELECT offer_id FROM raw_offers WHERE seller_id=old.seller_id);
END;
CREATE TRIGGER IF NOT EXISTS offer_update AFTER UPDATE ON raw_offers BEGIN
    DELETE FROM verified_index WHERE offer_id=old.offer_id;
END;
CREATE TRIGGER IF NOT EXISTS check_insert AFTER INSERT ON verification_log BEGIN
    DELETE FROM verified_index WHERE offer_id=new.offer_id;
END;
CREATE TRIGGER IF NOT EXISTS check_immutable_update BEFORE UPDATE ON verification_log BEGIN
    SELECT RAISE(ABORT,'verification_log is append-only');
END;
CREATE TRIGGER IF NOT EXISTS check_immutable_delete BEFORE DELETE ON verification_log BEGIN
    SELECT RAISE(ABORT,'verification_log is append-only');
END;
PRAGMA user_version = 2;
