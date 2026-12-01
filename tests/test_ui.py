from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.database import utc_now
from src.demo import seed_demo

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "ui" / "app.py"


def test_ui_displays_simulated_offer_without_network(db, monkeypatch):
    seed_demo(db, now=utc_now())
    monkeypatch.setenv("PHARMASAFE_DB", db.path)

    def forbidden(*args, **kwargs):
        raise AssertionError("La UI non deve usare la rete")

    monkeypatch.setattr("socket.create_connection", forbidden)
    monkeypatch.setattr("requests.sessions.Session.request", forbidden)
    app = AppTest.from_file(APP_PATH, default_timeout=10).run()
    assert not app.exception
    assert any("DATI SIMULATI" in w.value for w in app.warning)
    app.selectbox[0].select_index(0).run()
    assert not app.exception
    assert len(app.subheader) == 1
    assert "SIMULATO" in app.subheader[0].value
    app.selectbox[0].select_index(1).run()
    assert not app.exception
    assert len(app.subheader) == 0


def test_ui_missing_database(monkeypatch, tmp_path):
    monkeypatch.setenv("PHARMASAFE_DB", str(tmp_path / "absent.sqlite3"))
    app = AppTest.from_file(APP_PATH, default_timeout=10).run()
    assert not app.exception
    assert any("Database assente" in w.value for w in app.warning)
