import logging
import uuid
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.domain import Project, Task, TaskPriority, TaskStatus, User, UserRole
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskUpdate

logger = logging.getLogger(__name__)


class TaskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.project_repo = ProjectRepository(db)

    async def _check_task_access(
        self,
        task: Task,
        current_user: User,
        *,
        owner_only: bool = False,
    ) -> None:
        if current_user.role == UserRole.ADMIN:
            return

        project = await self.project_repo.get_by_id(task.project_id)
        is_project_owner = project is not None and project.owner_id == current_user.id
        is_assignee = task.assignee_id == current_user.id

        if owner_only:
            if not is_project_owner:
                raise ForbiddenException("Only the project owner can perform this action.")
        elif not (is_project_owner or is_assignee):
            raise ForbiddenException("You do not have access to this task.")

    async def get_tasks(
        self,
        current_user: User,
        skip: int = 0,
        limit: int = 10,
        project_id: uuid.UUID | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        assignee_id: uuid.UUID | None = None,
        sort_by: Literal["position", "priority", "due_date", "created_at", "title"] = "position",
        order: Literal["asc", "desc"] = "asc",
    ) -> list[Task]:
        if current_user.role == UserRole.ADMIN:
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

        # Якщо вказано конкретний проєкт — перевіряємо, чи має користувач до нього доступ
        if project_id is not None:
            project = await self.project_repo.get_by_id(project_id)
            if not project:
                raise NotFoundException("Project", project_id)
            if project.owner_id != current_user.id:
                raise ForbiddenException("You do not have access to tasks in this project.")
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

        # Без project_id звичайний користувач бачить задачі своїх проєктів або призначені йому
        stmt = (
            select(Task)
            .join(Project, Task.project_id == Project.id)
            .where(
                or_(
                    Project.owner_id == current_user.id,
                    Task.assignee_id == current_user.id,
                )
            )
            .offset(skip)
            .limit(limit)
        )
        if status is not None:
            stmt = stmt.where(Task.status == status)
        if priority is not None:
            stmt = stmt.where(Task.priority == priority)
        if assignee_id is not None:
            stmt = stmt.where(Task.assignee_id == assignee_id)

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_task(self, task_id: uuid.UUID, current_user: User) -> Task:
        task = await self.repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task", task_id)
        await self._check_task_access(task, current_user)
        return task

    async def create_task(self, data: TaskCreate, current_user: User) -> Task:
        project = await self.project_repo.get_by_id(data.project_id)
        if not project:
            raise NotFoundException("Project", data.project_id)

        if current_user.role != UserRole.ADMIN and project.owner_id != current_user.id:
            raise ForbiddenException("You can only create tasks in your own projects.")

        if data.assignee_id:
            user_stmt = select(User).where(User.id == data.assignee_id)
            user = (await self.db.execute(user_stmt)).scalar_one_or_none()
            if not user:
                raise NotFoundException("User", data.assignee_id)

        return await self.repo.create(data)

    async def update_task(
        self, task_id: uuid.UUID, data: TaskUpdate, current_user: User
    ) -> Task:
        task = await self.get_task(task_id, current_user)
        if data.assignee_id:
            user_stmt = select(User).where(User.id == data.assignee_id)
            user = (await self.db.execute(user_stmt)).scalar_one_or_none()
            if not user:
                raise NotFoundException("User", data.assignee_id)

        return await self.repo.update(task, data)

    async def delete_task(self, task_id: uuid.UUID, current_user: User) -> None:
        task = await self.repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task", task_id)
        await self._check_task_access(task, current_user, owner_only=True)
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
            while chunk := await file.read(1024 * 1024):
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

    async def attach_file_to_task(
        self, task_id: uuid.UUID, file: UploadFile, current_user: User
    ) -> Task:
        task = await self.get_task(task_id, current_user)
        file_path = await self.save_upload_file(file)
        task.attachment_path = file_path
        await self.db.commit()
        await self.db.refresh(task)
        return task