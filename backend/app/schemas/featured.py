"""Independent article curation input."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FeaturedArticlesIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    featured_article_ids: list[Annotated[int, Field(strict=True, gt=0)]] = Field(max_length=5)

    @field_validator('featured_article_ids')
    @classmethod
    def unique_ids(cls, value):
        if len(set(value)) != len(value):
            raise ValueError('featured article IDs must not contain duplicates')
        return value
