from __future__ import annotations
from datetime import date
from pydantic import BaseModel

class T(BaseModel):
    d: date | None = None

print('OK')
