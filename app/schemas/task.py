import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.domain import TaskPriority, TaskStatus


class TaskBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: datetime | None = None
    position: int = Field(default=0, ge=0)

class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: datetime | None = None
    project_id: uuid.UUID
    assignee_id: uuid.UUID | None = None

class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    position: int | None = Field(None, ge=0)
    due_date: datetime | None = None
    assignee_id: uuid.UUID | None = None

class TaskRead(TaskBase):
    id: uuid.UUID
    project_id: uuid.UUID
    assignee_id: uuid.UUID | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)