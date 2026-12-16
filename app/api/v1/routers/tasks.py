import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.api.v1.deps import CurrentUser, DbSession
from app.core.config import settings
from app.models.domain import Task, TaskPriority, TaskStatus
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter(prefix="/tasks", tags=["Tasks"])

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_TYPES = {"image/jpeg", "image/png", "application/pdf", "text/plain"}


@router.get("", response_model=list[TaskRead], summary="Отримати список завдань")
async def list_tasks(
    current_user: CurrentUser,
    db: DbSession,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    project_id: uuid.UUID | None = Query(None),
    status: TaskStatus | None = Query(None),
    priority: TaskPriority | None = Query(None),
    assignee_id: uuid.UUID | None = Query(None),
    sort_by: Literal["position", "priority", "due_date", "created_at", "title"] = Query(
        "position"
    ),
    order: Literal["asc", "desc"] = Query("asc"),
) -> list[Task]:
    service = TaskService(db)
    return await service.get_tasks(
        current_user=current_user,
        skip=skip,
        limit=limit,
        project_id=project_id,
        status=status,
        priority=priority,
        assignee_id=assignee_id,
        sort_by=sort_by,
        order=order,
    )


@router.post(
    "/{task_id}/attachment",
    summary="Завантажити вкладення до завдання",
    description="Приймає файли (PNG, JPEG, PDF, TXT) розміром до 5 МБ та прив'язує їх до завдання.",
    responses={
        403: {"description": "Недостатньо прав доступу"},
        404: {"description": "Завдання не знайдено"},
        413: {"description": "Файл занадто великий"},
        415: {"description": "Недозволений формат файлу"},
    },
)
async def upload_task_attachment(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> dict[str, str | None]:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Непідтримуваний формат файлу",
        )

    size = 0
    while chunk := await file.read(1024 * 1024):
        size += len(chunk)
        if size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Розмір файлу перевищує 5 МБ",
            )

    # Повертаємо покажчик файлу на початок, щоб сервіс міг зберегти його на диск
    await file.seek(0)

    service = TaskService(db)
    task = await service.attach_file_to_task(task_id, file, current_user)
    return {"filename": file.filename, "path": task.attachment_path}


@router.get(
    "/{task_id}/attachment",
    summary="Завантажити/отримати файл завдання",
    description="Повертає прикріплений до завдання файл клієнту.",
    response_class=FileResponse,
    responses={
        403: {"description": "Недостатньо прав доступу"},
        404: {"description": "Завдання або файл не знайдено"},
    },
)
async def download_task_attachment(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> FileResponse:
    service = TaskService(db)
    task = await service.get_task(task_id, current_user)
    if not task.attachment_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="До цього завдання не прикріплено файл",
        )

    upload_root = settings.UPLOAD_DIR.resolve()
    file_path = Path(task.attachment_path).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Файл не знайдено на сервері",
        )

    return FileResponse(path=file_path, filename=file_path.name)


@router.get("/{task_id}", response_model=TaskRead, summary="Отримати завдання за ID")
async def get_task(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Task:
    service = TaskService(db)
    return await service.get_task(task_id, current_user)


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити нове завдання",
)
async def create_task(
    data: TaskCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> Task:
    service = TaskService(db)
    return await service.create_task(data, current_user)


@router.patch("/{task_id}", response_model=TaskRead, summary="Оновити завдання")
async def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> Task:
    service = TaskService(db)
    return await service.update_task(task_id, data, current_user)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити завдання",
)
async def delete_task(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> None:
    service = TaskService(db)
    await service.delete_task(task_id, current_user)