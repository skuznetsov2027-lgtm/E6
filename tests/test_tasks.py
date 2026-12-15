import uuid
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.domain import Project, Task, User


async def _create_project_in_db(db_session: AsyncSession, owner: User) -> Project:
    """Допоміжна функція для створення проєкту, що належить поточному користувачеві."""
    project = Project(
        name="Test Project",
        description="Project for integration tests",
        owner_id=owner.id,
    )
    db_session.add(project)
    await db_session.commit()
    await db_session.refresh(project)
    return project


async def test_create_task_and_check_db(
    auth_client: AsyncClient, test_user: User, db_session: AsyncSession
) -> None:
    project = await _create_project_in_db(db_session, test_user)

    # 1. Запит на створення завдання
    response = await auth_client.post(
        "/api/v1/tasks",
        json={
            "title": "Тестове завдання",
            "description": "Опис завдання",
            "project_id": str(project.id),
        },
    )

    # 2. Перевірка відповіді API
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Тестове завдання"

    # 3. Перевірка стану бази даних
    result = await db_session.execute(
        select(Task).where(Task.id == uuid.UUID(data["id"]))
    )
    task_in_db = result.scalar_one_or_none()
    assert task_in_db is not None
    assert task_in_db.title == "Тестове завдання"


async def test_upload_and_download_file(
    auth_client: AsyncClient,
    test_user: User,
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)
    project = await _create_project_in_db(db_session, test_user)

    # Створюємо завдання
    res = await auth_client.post(
        "/api/v1/tasks",
        json={"title": "Task with file", "project_id": str(project.id)},
    )
    assert res.status_code == 201
    task_id = res.json()["id"]

    # 1. Спроба завантажити заборонений тип файлу (415)
    bad_type_res = await auth_client.post(
        f"/api/v1/tasks/{task_id}/attachment",
        files={"file": ("script.exe", b"binary", "application/x-msdownload")},
    )
    assert bad_type_res.status_code == 415

    # 2. Спроба завантажити завеликий файл (413)
    monkeypatch.setattr(settings, "MAX_FILE_SIZE", 10)
    big_file_res = await auth_client.post(
        f"/api/v1/tasks/{task_id}/attachment",
        files={"file": ("big.txt", b"0123456789012345", "text/plain")},
    )
    assert big_file_res.status_code == 413
    monkeypatch.setattr(settings, "MAX_FILE_SIZE", 5 * 1024 * 1024)

    # 3. Завантаження валідного файлу (200)
    file_content = b"Hello, FastAPI!"
    upload_res = await auth_client.post(
        f"/api/v1/tasks/{task_id}/attachment",
        files={"file": ("note.txt", file_content, "text/plain")},
    )
    assert upload_res.status_code == 200

    # Перевірка збереженого шляху в БД
    result = await db_session.execute(
        select(Task).where(Task.id == uuid.UUID(task_id))
    )
    task_in_db = result.scalar_one()
    assert task_in_db.attachment_path is not None

    # 4. Отримання файлу назад (200)
    download_res = await auth_client.get(f"/api/v1/tasks/{task_id}/attachment")
    assert download_res.status_code == 200
    assert download_res.content == file_content