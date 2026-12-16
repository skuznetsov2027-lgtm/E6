import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.task import TaskRead


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(None, max_length=500)


class ProjectCreate(ProjectBase):
    model_config = ConfigDict(extra="forbid")


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=500)


class ProjectRead(ProjectBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Схема для повернення проєкту разом із вкладеними завданнями
class ProjectWithTasksRead(ProjectRead):
    tasks: list[TaskRead] = []