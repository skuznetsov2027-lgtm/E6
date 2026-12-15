import uuid
from typing import Literal

from fastapi import APIRouter, Query, status

from app.api.v1.deps import CurrentUser, DbSession
from app.models.domain import Project
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectWithTasksRead
from app.services.project_service import ProjectService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
)


@router.get("", response_model=list[ProjectWithTasksRead])
async def list_projects(
    current_user: CurrentUser,
    db: DbSession,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, description="Пошук за назвою проєкту"),
    owner_id: uuid.UUID | None = Query(None),
    sort_by: Literal["name", "created_at"] = Query("created_at"),
    order: Literal["asc", "desc"] = Query("desc"),
) -> list[Project]:
    service = ProjectService(db)
    return await service.get_projects(
        current_user=current_user,
        skip=skip,
        limit=limit,
        search=search,
        owner_id=owner_id,
        sort_by=sort_by,
        order=order,
    )


@router.get("/{project_id}", response_model=ProjectWithTasksRead)
async def get_project(
    project_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Project:
    service = ProjectService(db)
    return await service.get_project(project_id, current_user)


@router.post("", response_model=ProjectWithTasksRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> Project:
    service = ProjectService(db)
    return await service.create_project(data, current_user)


@router.patch("/{project_id}", response_model=ProjectWithTasksRead)
async def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> Project:
    service = ProjectService(db)
    return await service.update_project(project_id, data, current_user)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> None:
    service = ProjectService(db)
    await service.delete_project(project_id, current_user)