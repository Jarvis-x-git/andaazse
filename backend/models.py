"""Only deliberate edits cross the write boundary. Quotes and source flags stay immutable."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .config import MAX_SECONDS

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Ingredient(Input):
    name: Short
    amount: str = Field(default="", max_length=80)


class EditStep(Input):
    source: int | None = Field(default=None, ge=0)
    instruction: Line
    cue: str = Field(default="", max_length=500)
    moment: float = Field(ge=0, le=MAX_SECONDS)
    checked: bool = False


class Edit(Input):
    revision: int = Field(ge=1)
    title: Short
    cook: str = Field(default="", max_length=80)
    ingredients: list[Ingredient] = Field(max_length=80)
    steps: list[EditStep] = Field(min_length=1, max_length=80)


class ClipError(Exception):
    """A message that is safe to display to the person who owns this clip."""
