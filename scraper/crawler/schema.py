from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


# One piece of page content. check_shape enforces what each type needs, for example a list must have items.
class Block(BaseModel):
    type: Literal['heading', 'paragraph', 'list', 'table', 'code']
    level: int | None = None
    text: str = ''
    data: dict = Field(default_factory=dict)

    @model_validator(mode='after')
    def check_shape(self):
        if self.type == 'heading' and (
            self.level is None or not 1 <= self.level <= 6 or not self.text
        ):
            raise ValueError('heading needs a level from 1 to 6 and text')
        if self.type in ('paragraph', 'code') and not self.text:
            raise ValueError(f'{self.type} needs text')
        if self.type == 'list' and not self.data.get('items'):
            raise ValueError('list needs items')
        if self.type == 'table' and 'rows' not in self.data:
            raise ValueError('table needs rows')
        return self


# The contract every document must meet before it is stored as a version. A page that fails it (a
# JavaScript shell with no content, say) is rejected instead of saved as an empty document.
class CleanDocument(BaseModel):
    id: UUID
    url: str
    site: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=500)
    blocks: list[Block] = Field(min_length=1)
    content_hash: str = Field(pattern='^[0-9a-f]{64}$')
    crawled_at: datetime
    version: int = Field(ge=1)
    fields: dict = Field(default_factory=dict)

    @field_validator('url')
    @classmethod
    def url_is_http(cls, value: str) -> str:
        if urlsplit(value).scheme not in ('http', 'https'):
            raise ValueError('url must be http or https')
        return value


# Records why a page failed validation and returns a short reason for the job's error message.
def reject(conn, crawl_id: str, url: str, error: ValidationError) -> str:
    details = [{'loc': [str(p) for p in e['loc']], 'msg': e['msg']} for e in error.errors()]
    reason = '; '.join('.'.join(d['loc']) + ': ' + d['msg'] for d in details)[:500]
    conn.execute(
        'INSERT INTO validation_rejections (crawl_id, url, reason, errors) VALUES (%s, %s, %s, %s)',
        (crawl_id, url, reason, Jsonb(details)),
    )
    return reason
