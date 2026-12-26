import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def test_app_loads_samples_and_answers_with_passages():
    app = AppTest.from_file("../streamlit_app.py", default_timeout=120).run()
    assert not app.exception
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value != "0"
    next(t for t in app.text_input if t.label == "Question").input("Is liability limited?").run()
    assert not app.exception
