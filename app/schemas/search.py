"""Pydantic schemas for photo search."""

from pydantic import BaseModel


class SearchPhotoResponse(BaseModel):
    record_id: int
    answer: str

