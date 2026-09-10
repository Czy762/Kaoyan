from __future__ import annotations
from datetime import date
from pydantic import BaseModel

class CheckinBody(BaseModel):
    expected_version: int = 1
    date: date | None = None
    profile_id: str | None = None

print('CheckinBody OK')
print(CheckinBody())
