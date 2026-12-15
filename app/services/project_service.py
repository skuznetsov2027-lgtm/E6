import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.domain import Project, User, UserRole
from app.repositories.project_repository import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ProjectRepository(db)

    def _check_access(self, project: Project, current_user: User) -> None:
        if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenException("You do not have access to this project.")

    async def get_projects(
        self,
        current_user: User,
        skip: int = 0,
        limit: int = 10,
        search: str | None = None,
        owner_id: uuid.UUID | None = None,
        sort_by: str = "created_at",
        order: str = "desc",
    ) -> list[Project]:
        # Звичайний користувач бачить лише свої проєкти; ADMIN може бачити всі або фільтрувати
        effective_owner_id = (
            owner_id if current_user.role == UserRole.ADMIN else current_user.id
        )
        return await self.repo.get_all(
            skip=skip,
            limit=limit,
            search=search,
            owner_id=effective_owner_id,
            sort_by=sort_by,
            order=order,
        )

    async def get_project(self, project_id: uuid.UUID, current_user: User) -> Project:
        project = await self.repo.get_by_id(project_id)
        if not project:
            raise NotFoundException("Project", project_id)
        self._check_access(project, current_user)
        return project

    async def create_project(self, data: ProjectCreate, current_user: User) -> Project:
        if current_user.role != UserRole.ADMIN and data.owner_id != current_user.id:
            raise ForbiddenException("You can only create projects for yourself.")

        user_stmt = select(User).where(User.id == data.owner_id)
        user = (await self.db.execute(user_stmt)).scalar_one_or_none()
        if not user:
            raise NotFoundException("User", data.owner_id)

        return await self.repo.create(data)

    async def update_project(
        self, project_id: uuid.UUID, data: ProjectUpdate, current_user: User
    ) -> Project:
        project = await self.get_project(project_id, current_user)
        return await self.repo.update(project, data)

    async def delete_project(self, project_id: uuid.UUID, current_user: User) -> None:
        project = await self.get_project(project_id, current_user)
        await self.repo.delete(project)