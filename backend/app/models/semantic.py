"""Semantic understanding API request models."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

SemanticQuery = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4000),
]


class SemanticParseRequest(BaseModel):
    """Natural-language request submitted for semantic parsing."""

    model_config = ConfigDict(extra="forbid")

    query: SemanticQuery
