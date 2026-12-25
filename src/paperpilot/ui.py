"""Web page. Start it with: uv run streamlit run src/paperpilot/ui.py"""

import tempfile
from pathlib import Path

import httpx2
import psycopg
import pymupdf
import streamlit as st
from google.genai import errors
from pydantic import ValidationError

from paperpilot.answer import ask_gemini
from paperpilot.citations import find_source
from paperpilot.config import settings
from paperpilot.library import add_paper
from paperpilot.models import Message
from paperpilot.search import search
from paperpilot.store import (
    connect,
    list_conversations,
    list_papers,
    load_messages,
    save_message,
    start_conversation,
)


def show(message: Message) -> None:
    # st.text, not st.markdown: text from a PDF or the model must not become links or images.
    with st.chat_message("user"):
        st.text(message.question)
    with st.chat_message("assistant"):
        if not message.citations:
            st.text("Not in the papers (or the search did not find it).")
        for citation in message.citations:
            claim, chunk = citation.claim, citation.chunk
            st.text(claim.text)
            if chunk and find_source(claim, [chunk]):
                with st.expander(f"Quote verified, page {chunk.page}", icon="✅"):
                    st.text(f"{chunk.paper}, page {chunk.page}\n\nQuote: {claim.quote}")
                    st.caption("The passage it comes from:")
                    st.text(chunk.text)
            else:
                with st.expander("NOT VERIFIED: this quote is not in the passage", icon="⚠️"):
                    st.text(claim.quote)


def upload(conn: psycopg.Connection) -> None:
    for file in st.file_uploader("Add papers", type="pdf", accept_multiple_files=True):
        with tempfile.TemporaryDirectory() as folder, st.spinner(f"Reading {file.name}"):
            path = Path(folder) / Path(file.name).name
            path.write_bytes(file.getvalue())
            try:
                add_paper(conn, path)  # returns at once if the paper is already saved
            except (ValueError, pymupdf.FileDataError) as error:
                st.error(f"Can't read {file.name}: {error}")


@st.cache_resource(validate=lambda conn: not conn.closed)
def open_database() -> psycopg.Connection:
    return connect(settings.database_url)


st.set_page_config(page_title="PaperPilot", page_icon="📄")
st.title("PaperPilot")

try:
    conn = open_database()
except psycopg.Error as error:
    st.error(f"Can't open the database. Is PostgreSQL running? {error}")
    st.stop()

with st.sidebar:
    upload(conn)
    papers = list_papers(conn)
    chosen = st.multiselect(
        "Search in", papers, format_func=lambda paper: paper.title, placeholder="All papers"
    )
    if st.button("New chat"):
        st.session_state.chat = None
    for conversation in list_conversations(conn):
        if st.button(conversation.title, key=f"chat-{conversation.id}", type="tertiary"):
            st.session_state.chat = conversation.id

chat = st.session_state.get("chat")
if chat:
    for message in load_messages(conn, chat):
        show(message)

if not papers:
    st.info("Add a PDF in the sidebar to start.")
if not settings.gemini_api_key.get_secret_value():
    st.warning("Put your GEMINI_API_KEY in .env, then restart, to get answers.")
    st.stop()

if question := st.chat_input("Ask about your papers", disabled=not papers):
    try:
        with st.spinner("Searching and answering"):
            found = search(conn, chosen or papers, question)
            answer = ask_gemini(question, found, papers)
    except (errors.APIError, httpx2.HTTPError) as error:
        st.error(f"Gemini request failed: {error}")
        st.stop()
    except ValidationError:
        st.error("Gemini sent back an unreadable answer. Try again.")
        st.stop()
    if not chat:
        chat = st.session_state.chat = start_conversation(conn, question[:60])
    save_message(conn, chat, question, answer, found)
    st.rerun()  # shows the saved answer, and the new chat in the sidebar
