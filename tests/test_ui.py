from pathlib import Path

import pytest
import streamlit as st
from pydantic import SecretStr
from streamlit.testing.v1 import AppTest

from paperpilot import answer, search
from paperpilot.config import settings
from paperpilot.models import Answer, Chunk, Claim
from paperpilot.store import closest_chunks, save_paper

UI = str(Path(__file__).parent.parent / "src/paperpilot/ui.py")
TEXT = "The model reaches an error of five percent on the test set."


@pytest.fixture
def app(conn, monkeypatch):
    vector = [1.0] + [0.0] * 383
    paper_id = save_paper(conn, "My paper", "a", [Chunk(id=0, page=7, text=TEXT)], [vector])
    found = closest_chunks(conn, [paper_id], vector, 5)
    claims = [
        Claim(text="Real claim", chunk_id=found[0].id, quote="reaches an error of five percent"),
        Claim(text="Fake claim", chunk_id=found[0].id, quote="reaches an error of one percent"),
    ]
    monkeypatch.setattr(settings, "database_url", "postgresql://localhost:5433/paperpilot_test")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("fake"))
    monkeypatch.setattr(search, "search", lambda *args: found)
    monkeypatch.setattr(answer, "ask_gemini", lambda *args: Answer(found=True, claims=claims))
    st.cache_resource.clear()
    return AppTest.from_file(UI, default_timeout=20).run()


def test_citation_opens_its_passage_and_fake_quote_is_flagged(app):
    app.chat_input[0].set_value("What is the error?").run()
    assert not app.exception
    labels = [expander.label for expander in app.expander]
    assert labels == ["Quote verified, page 7", "NOT VERIFIED: this quote is not in the passage"]
    assert TEXT in [text.value for text in app.expander[0].text]


def test_chat_can_be_reopened(app):
    app.chat_input[0].set_value("What is the error?").run()
    app.button[0].click().run()  # New chat
    assert not app.expander
    app.button[1].click().run()  # the saved chat
    assert len(app.expander) == 2
