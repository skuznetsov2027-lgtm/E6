import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, get_db
from app.models.domain import Project
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectWithTasksRead
from app.services.project_service import ProjectService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    dependencies=[Depends(get_current_user)],
)

@router.get("", response_model=list[ProjectWithTasksRead])
async def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, description="Пошук за назвою проєкту"),
    owner_id: uuid.UUID | None = Query(None),
    sort_by: Literal["name", "created_at"] = Query("created_at"),
    order: Literal["asc", "desc"] = Query("desc"),
    db: AsyncSession = Depends(get_db),
) -> list[Project]:
    service = ProjectService(db)
    return await service.get_projects(skip, limit, search, owner_id, sort_by, order)


@router.get("/{project_id}", response_model=ProjectWithTasksRead)
async def get_project(project_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> Project:
    service = ProjectService(db)
    return await service.get_project(project_id)


@router.post("", response_model=ProjectWithTasksRead, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate, db: AsyncSession = Depends(get_db)) -> Project:
    service = ProjectService(db)
    return await service.create_project(data)


@router.patch("/{project_id}", response_model=ProjectWithTasksRead)
async def update_project(
    project_id: uuid.UUID, data: ProjectUpdate, db: AsyncSession = Depends(get_db)
) -> Project:
    service = ProjectService(db)
    return await service.update_project(project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> None:
    service = ProjectService(db)
    await service.delete_project(project_id)