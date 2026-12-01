-- Schema v1. Le verifiche sono snapshot immutabili legati a subject_hash.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS drugs (
    aic TEXT PRIMARY KEY CHECK(length(aic)=9 AND aic NOT GLOB '*[^0-9]*'),
    commercial_name TEXT NOT NULL, dosage TEXT NOT NULL,
    formulation TEXT NOT NULL, package TEXT NOT NULL,
    online_sale_allowed INTEGER CHECK(online_sale_allowed IN (0,1)),
    source_url TEXT NOT NULL, source_retrieved_at TEXT NOT NULL,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1))
);
CREATE TABLE IF NOT EXISTS drug_ingredients (
    drug_aic TEXT NOT NULL REFERENCES drugs(aic),
    ingredient TEXT NOT NULL, strength TEXT,
    PRIMARY KEY(drug_aic, ingredient)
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
PRAGMA user_version = 1;
