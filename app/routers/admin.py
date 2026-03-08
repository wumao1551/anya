"""Admin API: manage admin-provided materials."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.material import Material
from app.models.user import User

from pydantic import BaseModel


router = APIRouter(prefix="/api/admin", tags=["admin"])


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Require current user to be admin."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


class AdminMaterialCreate(BaseModel):
    title: str
    description: str | None = None
    type: str  # link/file
    url: str | None = None
    file_path: str | None = None
    visibility: str = "public"  # admin materials default public


class AdminMaterialPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    type: str | None = None
    url: str | None = None
    file_path: str | None = None
    visibility: str | None = None


class AdminMaterialResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    type: str
    url: str | None = None
    file_path: str | None = None
    source: str
    owner_id: int | None = None
    visibility: str

    class Config:
        from_attributes = True


@router.get("/materials", response_model=list[AdminMaterialResponse])
async def list_admin_materials(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[AdminMaterialResponse]:
    res = await db.execute(
        select(Material).where(Material.source == "admin").order_by(Material.id.desc())
    )
    rows = res.scalars().all()
    return [AdminMaterialResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post("/materials", response_model=AdminMaterialResponse)
async def create_admin_material(
    body: AdminMaterialCreate,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminMaterialResponse:
    t = body.type.strip().lower()
    if t not in ("link", "file"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="type must be 'link' or 'file'",
        )
    vis = (body.visibility or "public").strip().lower()
    if vis not in ("private", "public"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="visibility must be 'private' or 'public'",
        )
    if not body.title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="title is required",
        )
    if t == "link":
        if not body.url or not body.url.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="url is required when type is 'link'",
            )
    else:
        if not body.file_path or not body.file_path.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="file_path is required when type is 'file'",
            )

    row = Material(
        title=body.title.strip(),
        description=body.description,
        type=t,
        url=body.url.strip() if body.url else None,
        file_path=body.file_path.strip() if body.file_path else None,
        source="admin",
        owner_id=admin_user.id,
        visibility=vis,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    return AdminMaterialResponse.model_validate(row, from_attributes=True)


@router.patch("/materials/{material_id}", response_model=AdminMaterialResponse)
async def patch_admin_material(
    material_id: int,
    body: AdminMaterialPatch,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminMaterialResponse:
    res = await db.execute(
        select(Material).where(Material.id == material_id, Material.source == "admin")
    )
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material not found")

    if body.title is not None:
        if not body.title.strip():
            raise HTTPException(status_code=400, detail="title cannot be empty")
        row.title = body.title.strip()
    if body.description is not None:
        row.description = body.description
    if body.type is not None:
        t = body.type.strip().lower()
        if t not in ("link", "file"):
            raise HTTPException(status_code=400, detail="type must be 'link' or 'file'")
        row.type = t
    if body.visibility is not None:
        vis = body.visibility.strip().lower()
        if vis not in ("private", "public"):
            raise HTTPException(status_code=400, detail="visibility must be 'private' or 'public'")
        row.visibility = vis
    if body.url is not None:
        row.url = body.url
    if body.file_path is not None:
        row.file_path = body.file_path

    # Basic consistency: if link then need url; if file then need file_path
    if row.type == "link" and not (row.url and row.url.strip()):
        raise HTTPException(status_code=400, detail="url is required when type is 'link'")
    if row.type == "file" and not (row.file_path and row.file_path.strip()):
        raise HTTPException(status_code=400, detail="file_path is required when type is 'file'")

    db.add(row)
    await db.flush()
    await db.refresh(row)
    return AdminMaterialResponse.model_validate(row, from_attributes=True)


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_admin_material(
    material_id: int,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    res = await db.execute(
        select(Material).where(Material.id == material_id, Material.source == "admin")
    )
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material not found")
    await db.delete(row)

