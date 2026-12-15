import logging
import uuid
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundException
from app.models.domain import Task, TaskPriority, TaskStatus, User
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskUpdate

logger = logging.getLogger(__name__)

class TaskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.project_repo = ProjectRepository(db)

    async def get_tasks(
        self,
        skip: int = 0,
        limit: int = 10,
        project_id: uuid.UUID | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        assignee_id: uuid.UUID | None = None,
        sort_by: Literal["position", "priority", "due_date", "created_at", "title"] = "position",
        order: Literal["asc", "desc"] = "asc",
    ) -> list[Task]:
        return await self.repo.get_all(
            skip=skip,
            limit=limit,
            project_id=project_id,
            status=status,
            priority=priority,
            assignee_id=assignee_id,
            sort_by=sort_by,
            order=order,
        )

    async def get_task(self, task_id: uuid.UUID) -> Task:
        task = await self.repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task", task_id)
        return task

    async def create_task(self, data: TaskCreate) -> Task:
        # Перевіряємо існування проєкту
        project = await self.project_repo.get_by_id(data.project_id)
        if not project:
            raise NotFoundException("Project", data.project_id)

        # Якщо вказано виконавця, перевіряємо чи він існує
        if data.assignee_id:
            user_stmt = select(User).where(User.id == data.assignee_id)
            user = (await self.db.execute(user_stmt)).scalar_one_or_none()
            if not user:
                raise NotFoundException("User", data.assignee_id)

        return await self.repo.create(data)

    async def update_task(self, task_id: uuid.UUID, data: TaskUpdate) -> Task:
        task = await self.get_task(task_id)
        if data.assignee_id:
            user_stmt = select(User).where(User.id == data.assignee_id)
            user = (await self.db.execute(user_stmt)).scalar_one_or_none()
            if not user:
                raise NotFoundException("User", data.assignee_id)

        return await self.repo.update(task, data)

    async def delete_task(self, task_id: uuid.UUID) -> None:
        task = await self.get_task(task_id)
        await self.repo.delete(task)

    async def save_upload_file(self, file: UploadFile) -> str:
        if file.content_type not in settings.ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Непідтримуваний тип файлу: {file.content_type}",
            )

        settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename or "").suffix
        unique_name = f"{uuid.uuid4().hex}{ext}"
        file_path = settings.UPLOAD_DIR / unique_name

        size = 0
        with file_path.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # по 1 МБ
                size += len(chunk)
                if size > settings.MAX_FILE_SIZE:
                    buffer.close()
                    file_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="Розмір файлу перевищує ліміт 5 МБ",
                    )
                buffer.write(chunk)

        return str(file_path)

    async def attach_file_to_task(self, task_id: uuid.UUID, file: UploadFile) -> Task:
        task = await self.get_task(task_id)
        file_path = await self.save_upload_file(file)
        task.attachment_path = file_path
        await self.db.commit()
        await self.db.refresh(task)
        return task