from pydantic import BaseModel, Field
from typing import Optional

class RawEmail(BaseModel):
    id: str
    subject: str = ""
    from_header: str = ""
    to_header: str = ""
    date: str = ""
    body: str = ""
    folder_type: str = ""
    monitored_email: str = ""

class CleanEmail(BaseModel):
    id: str
    date: Optional[str] = None
    time: Optional[str] = None
    name: Optional[str] = None
    company_name: Optional[str] = None
    from_header: str = ""
    to_header: str = ""
    subject: str = ""
    mail_body: str = ""
    type: str = ""
    contact: Optional[str] = None
    monitored_email: str = ""
