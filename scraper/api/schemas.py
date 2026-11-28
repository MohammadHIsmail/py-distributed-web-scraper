from typing import Literal

from pydantic import BaseModel, Field


# Request bodies. FastAPI validates them before a route runs and answers 422 when they do not fit.
class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


# mode 'full' crawls from the seeds; 'incremental' also re-checks every page already known.
class StartCrawl(BaseModel):
    site_key: str
    mode: Literal['full', 'incremental'] = 'full'
