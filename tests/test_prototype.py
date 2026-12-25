import pymupdf
import pytest

from paperpilot.chunk import split_pages
from paperpilot.citations import quote_in_passage
from paperpilot.cli import format_answer
from paperpilot.models import Answer, Chunk, Claim, Page
from paperpilot.parse import read_pages

PASSAGE = (
    "We propose a state-of-\nthe-art detec-\ntor. "
    "The e\ufb03cient model reaches an error of -0.5 percent on the test set."
)


def test_pdf_pages_keep_their_numbers(tmp_path):
    path = tmp_path / "paper.pdf"
    with pymupdf.open() as pdf:
        for text in ("first page", "second page"):
            pdf.new_page().insert_text((72, 72), text)
        pdf.save(path)
    assert [(p.number, p.text.strip()) for p in read_pages(path)] == [
        (1, "first page"),
        (2, "second page"),
    ]


def test_pdf_without_text_is_rejected(tmp_path):
    path = tmp_path / "scan.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    with pytest.raises(ValueError, match="no text"):
        read_pages(path)


def test_other_files_are_rejected(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("not a pdf")
    with pytest.raises(ValueError, match="not a PDF"):
        read_pages(path)


@pytest.mark.parametrize(
    "count, expected", [(0, 0), (1, 1), (200, 1), (201, 2), (360, 2), (361, 3)]
)
def test_chunks_cover_every_word(count, expected):
    words = [f"w{i}" for i in range(count)]
    chunks = split_pages([Page(number=1, text=" ".join(words))])
    assert len(chunks) == expected
    assert {word for chunk in chunks for word in chunk.text.split()} == set(words)


def test_chunks_never_cross_a_page():
    chunks = split_pages([Page(number=1, text="one"), Page(number=2, text="two")])
    assert [(c.id, c.page, c.text) for c in chunks] == [(0, 1, "one"), (1, 2, "two")]


@pytest.mark.parametrize(
    "quote, expected",
    [
        ("We propose a state-of-the-art detector.", True),
        ("The efficient model reaches an error of -0.5 percent", True),
        ("0.5 percent on the test set", False),  # lost the minus sign
        ("model reaches an error of -0", False),  # cut the number short
        ("The efficient model reaches an accuracy of 99", False),  # invented
        ("the test set", False),  # too short to prove anything
        ("", False),
    ],
)
def test_quote_check(quote, expected):
    assert quote_in_passage(quote, PASSAGE) is expected


def test_only_real_quotes_are_shown_as_verified():
    chunks = [Chunk(id=0, paper="A", page=4, text=PASSAGE)]
    real = "The efficient model reaches an error of"
    claims = [
        Claim(text="real", chunk_id=0, quote=real),
        Claim(text="invented", chunk_id=0, quote="This sentence is not in the paper"),
        Claim(text="wrong chunk", chunk_id=9, quote=real),
    ]
    output = format_answer(Answer(found=True, claims=claims), chunks)
    assert output.count("A, page 4, quote verified") == 1
    assert output.count("NOT VERIFIED") == 2


def test_missing_answer_is_refused():
    assert format_answer(Answer(found=False, claims=[]), []).startswith("Not in the papers")
