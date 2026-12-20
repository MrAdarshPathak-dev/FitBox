from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class AdminView(BaseModel):
    email: EmailStr


class MemberInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    membership_start: date
    membership_end: date
    notes: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def valid_membership_dates(self):
        if self.membership_end < self.membership_start:
            raise ValueError("Membership end date must be on or after the start date.")
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Name cannot be blank.")
        return self


class MemberView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str | None
    phone: str | None
    membership_start: date
    membership_end: date
    notes: str | None
    created_at: datetime
    status: str | None = None


class ProgressInput(BaseModel):
    recorded_on: date
    weight_kg: float | None = Field(default=None, gt=0, le=500)
    waist_cm: float | None = Field(default=None, gt=0, le=300)
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_measurement(self):
        if self.weight_kg is None and self.waist_cm is None:
            raise ValueError("Enter at least one measurement.")
        return self


class ProgressView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    member_id: int
    recorded_on: date
    weight_kg: float | None
    waist_cm: float | None
    notes: str | None


class AnnouncementInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=5000)


class AnnouncementView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    body: str
    created_at: datetime
