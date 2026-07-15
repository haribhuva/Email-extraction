from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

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

class CleanWithContactEmail(BaseModel):
    """New schema: transactional email log with structured contact references."""
    message_id: str
    subject: str = ""
    from_header: str = ""
    to_header: str = ""
    body: str = ""
    date: Optional[datetime] = None
    involved_contacts: List[str] = Field(default_factory=list)
    folder_type: str = ""
    monitored_email: str = ""
    contact_number: Optional[str] = None

class Contact(BaseModel):
    """Master directory of contact entities. Scoped per monitored_email."""
    email: str
    monitored_email: str
    name: Optional[str] = None
    company_name: Optional[str] = None
    phones: List[str] = Field(default_factory=list)
    role: Optional[str] = None
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None

