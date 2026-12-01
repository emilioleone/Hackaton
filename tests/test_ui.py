from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.database import Database, utc_now
from src.demo import seed_demo
from src.models import Drug
from src.ui import app as frontend

APP = Path(__file__).resolve().parents[1] / "app.py"


def search(app, query):
    app.text_input[0].set_value(query)
    next(button for button in app.button if button.label == "Cerca").click()
    app.run()

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "ui" / "app.py"


def test_ui_disambiguation_and_evidence_without_network(db, monkeypatch):
    seed_demo(db, now=utc_now())
    monkeypatch.setenv("PHARMASAFE_MODE", "demo")
    monkeypatch.setenv("PHARMASAFE_DB", db.path)

    def forbidden(*args, **kwargs):
        raise AssertionError("La UI non deve usare la rete")

    monkeypatch.setattr("socket.create_connection", forbidden)
    monkeypatch.setattr("requests.sessions.Session.request", forbidden)
    app = AppTest.from_file(APP_PATH, default_timeout=10).run()
    assert not app.exception
    assert any("DATI SIMULATI" in w.value for w in app.warning)
    search(app, "DemoCalma")
    assert not app.subheader
    assert len([b for b in app.button if b.label == "Esplora confezione"]) == 2
    app.button(key="package:000000001").click().run()
    assert not app.exception
    assert len(app.subheader) == 1
    assert "SIMULATO" in app.subheader[0].value
    assert not any("4,90" in item.value or "€" in item.value for item in [*app.text, *app.markdown])
    app.button(key="source:demo-pass").click().run()
    assert any("Scheda della fonte simulata" in item.value for item in app.markdown)
    assert any("https://registro.invalid/demo/sellers" in item.value for item in app.text)
    app.button(key="source:demo-pass").click().run()
    assert not any("Scheda della fonte simulata" in item.value for item in app.markdown)
    assert any(box.label == "Perché questa offerta viene mostrata?" for box in app.expander)
    assert any("fixture://SIMULATED/demo-pass" in item.value for item in app.text)
    next(b for b in app.button if b.label == "Cambia confezione").click().run()
    app.button(key="package:000000002").click().run()
    assert not app.exception
    assert not app.subheader
    assert any("Nessuna offerta pubblicata" in item.value for item in app.info)


def test_ui_empty_unknown_ineligible_and_monitor(db, monkeypatch):
    seed_demo(db, now=utc_now())
    monkeypatch.setenv("PHARMASAFE_MODE", "demo")
    monkeypatch.setenv("PHARMASAFE_DB", db.path)
    app = AppTest.from_file(APP).run()
    search(app, "")
    assert any("Inserisci il nome" in item.value for item in app.info)
    search(app, "000000009")
    assert any("Nessuna confezione" in item.value for item in app.info)
    search(app, "000000003")
    assert not app.subheader
    assert any("Vendita online non ammessa" in item.value for item in app.error)
    app.radio[0].set_value("Index Monitor").run(timeout=20)
    assert not app.exception
    assert not app.error
    assert [metric.value for metric in app.metric[:3]] == ["4", "1", "3"]
    assert any(metric.label == "Latenza mediana di ricerca" for metric in app.metric)


def test_ui_missing_database(monkeypatch, tmp_path):
    monkeypatch.setenv("PHARMASAFE_MODE", "demo")
    monkeypatch.setenv("PHARMASAFE_DB", str(tmp_path / "absent.sqlite3"))
    app = AppTest.from_file(APP_PATH, default_timeout=10).run()
    assert not app.exception
    assert any("Database assente" in w.value for w in app.warning)


def test_ui_unknown_eligibility_shows_catalogue_only(db, monkeypatch):
    seed_demo(db, now=utc_now())
    drug = next(drug for drug in db.list_drugs() if drug.aic == "000000003")
    db.upsert_drug(Drug.model_validate(drug.model_dump() | {"online_sale_allowed": None}))
    monkeypatch.setenv("PHARMASAFE_MODE", "demo")
    monkeypatch.setenv("PHARMASAFE_DB", db.path)
    app = AppTest.from_file(APP).run()
    search(app, "000000003")
    assert not app.exception
    assert not app.subheader
    assert any("Informazioni insufficienti" in item.value for item in app.warning)


def test_ui_real_mode_reads_an_empty_offline_database(tmp_path, monkeypatch):
    path = tmp_path / "offline.sqlite3"
    with Database(path) as db:
        db.initialize()
    monkeypatch.setenv("PHARMASAFE_MODE", "real")
    monkeypatch.setenv("PHARMASAFE_DB", str(path))
    app = AppTest.from_file(APP).run()
    app.radio[0].set_value("Index Monitor").run()
    assert not app.exception
    assert not app.error
    assert not app.warning
    assert [metric.value for metric in app.metric[:3]] == ["0", "0", "0"]


def test_ui_pitch_navigation_and_expiration(db, monkeypatch):
    seed_demo(db, now=utc_now(), extended=True)
    monkeypatch.setenv("PHARMASAFE_MODE", "demo")
    monkeypatch.setenv("PHARMASAFE_DB", db.path)
    app = AppTest.from_file(APP).run()
    assert any("La tua salute merita una ricerca sicura." in item.value for item in app.markdown)
    app.button(key="example:DemoAmbra").click().run()
    assert any("A quale confezione" in item.value for item in app.header)
    app.button(key="package:000000012").click().run()
    assert not any(box.label == "Perché questa offerta viene mostrata?" for box in app.expander)
    assert any("Nessuna offerta pubblicata" in item.value for item in app.info)
    next(button for button in app.button if button.label == "Torna alla homepage").click().run()
    assert app.text_input[0].value == ""
    app.radio[0].set_value("Come funziona").run()
    assert any("Come funziona PharmaSafe" in item.value for item in app.header)
    assert any("Logo identificativo nazionale" in item.value for item in app.markdown)
    app.radio[0].set_value("Index Monitor").run(timeout=20)
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Pubblicate nell’indice"] == "10"
    assert metrics["Pubblicazioni scadute"] == "3"
    assert metrics["Consultabili"] == "7"
    assert not app.exception


def test_ui_invalid_database_explains_error_without_falling_back(tmp_path, monkeypatch):
    path = tmp_path / "unreadable.sqlite3"
    path.write_text("invalid database", encoding="utf-8")
    monkeypatch.setenv("PHARMASAFE_MODE", "real")
    monkeypatch.setenv("PHARMASAFE_DB", str(path))
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert not app.warning
    assert any("Database non disponibile o incompatibile" in item.value for item in app.error)


def test_real_source_button_targets_documentary_reference(db, monkeypatch):
    seller = frontend.SearchEngine(db, is_simulated=True).seller("seller-demo")
    source_url = "https://example.test/registro"
    seller = seller.model_copy(update={"is_simulated": False, "source_url": source_url})
    buttons = []
    monkeypatch.setattr(frontend.st, "caption", lambda *_: None)
    monkeypatch.setattr(frontend.st, "link_button", lambda label, url, **kwargs: buttons.append(url))
    frontend._seller_source(seller, "example")
    frontend._seller_source(seller.model_copy(update={"source_url": "https://registro.invalid/demo"}), "example")
    assert buttons == [source_url]


def test_legacy_evidence_money_is_omitted():
    details = "Titolo corrispondente; € 4,90, 5.10 EUR, prezzo: 6,50, price_cents=700"
    sanitized = frontend._MONEY.sub("[importo omesso]", details)
    assert sanitized.count("[importo omesso]") == 4
    assert sanitized.startswith("Titolo corrispondente")


def test_shop_link_requires_real_current_verified_offer(db, monkeypatch):
    engine = frontend.SearchEngine(db, is_simulated=True)
    result = engine.search("000000001").offers[0]
    drug = db.get_drug("000000001").model_copy(update={"is_simulated": False})
    seller = engine.seller("seller-demo").model_copy(update={"is_simulated": False, "domain": "pharmacy.example"})
    offer = result.offer.model_copy(update={"is_simulated": False, "url": "https://pharmacy.example/product"})
    result = result.model_copy(update={"offer": offer})
    checks = tuple(c.model_copy(update={"is_simulated": False}) for c in engine.evidence(drug.aic, offer.offer_id))
    links = []
    monkeypatch.setattr(frontend.st, "link_button", lambda label, url, **kwargs: links.append(url))
    monkeypatch.setattr(frontend.st, "caption", lambda *_: None)
    monkeypatch.setattr(frontend, "utc_now", lambda: result.verified_at)
    frontend._shop_link(drug, seller, result, checks)
    assert links == [offer.url]
    links.clear()
    frontend._shop_link(drug.model_copy(update={"online_sale_allowed": False}), seller, result, checks)
    frontend._shop_link(drug, seller.model_copy(update={"authorized": None}), result, checks)
    frontend._shop_link(drug, seller, result, checks[:-1])
    frontend._shop_link(drug, seller.model_copy(update={"domain": "other.example"}), result, checks)
    frontend._shop_link(drug, seller, result.model_copy(update={"expires_at": result.verified_at}), checks)
    frontend._shop_link(drug, seller, result.model_copy(update={"offer": offer.model_copy(update={"is_simulated": True})}), checks)
    assert links == []
