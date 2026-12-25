from pydantic import BaseModel


class Page(BaseModel):
    number: int
    text: str


class Paper(BaseModel):
    id: int
    title: str
    opening: str  # first words of page 1, usually the title and authors


class Chunk(BaseModel):
    id: int
    paper_id: int = 0  # 0 until the paper is saved
    paper: str = ""
    page: int
    text: str


class Claim(BaseModel):
    text: str
    chunk_id: int
    quote: str


class Citation(BaseModel):
    claim: Claim
    chunk: Chunk | None  # None if the model named a passage it wasn't given


class Message(BaseModel):
    question: str
    citations: list[Citation]  # empty means "not in the papers"


class Conversation(BaseModel):
    id: int
    title: str


class Answer(BaseModel):
    found: bool  # False means "not in the papers"
    claims: list[Claim]
