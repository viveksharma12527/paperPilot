from pydantic import BaseModel


class Page(BaseModel):
    number: int
    text: str


class Chunk(BaseModel):
    id: int
    page: int
    text: str


class Claim(BaseModel):
    text: str
    chunk_id: int
    quote: str


class Answer(BaseModel):
    found: bool  # False means "not in the paper"
    claims: list[Claim]
