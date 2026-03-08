"""Materials API: learning resources list and creation (links/files)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models.material import Material
from app.models.favorite import Favorite
from app.models.user import User

from pydantic import BaseModel


router = APIRouter(prefix="/api/materials", tags=["materials"])


class MaterialBase(BaseModel):
    title: str
    description: str | None = None
    type: str  # "link" or "file"
    url: str | None = None
    file_path: str | None = None
    source: str
    owner_id: int | None = None
    visibility: str


class MaterialResponse(MaterialBase):
    id: int
    file_size: int | None = None
    owner_name: str | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class MaterialPatch(BaseModel):
    """Partial update for material (owner only)."""

    title: str | None = None
    description: str | None = None
    visibility: str | None = None
    url: str | None = None  # For type=link only


def _materials_root() -> Path:
    """Root directory for uploaded materials under static/uploads/materials."""
    base = Path(__file__).resolve().parent.parent  # app/
    return base / "static" / "uploads" / "materials"


@router.post("", response_model=MaterialResponse)
async def create_material(
    title: Annotated[str, Form(...)],
    type: Annotated[str, Form(..., description="link or file")],
    description: Annotated[str | None, Form()] = None,
    url: Annotated[str | None, Form()] = None,
    visibility: Annotated[str, Form()] = "private",
    file: Annotated[UploadFile | None, File()] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Create a learning material for current user (link or file)."""
    t = type.strip().lower()
    if t not in ("link", "file"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="type must be 'link' or 'file'",
        )

    vis = (visibility or "private").strip().lower()
    if vis not in ("private", "public"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="visibility must be 'private' or 'public'",
        )

    if not title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="title is required",
        )

    stored_url: str | None = None
    stored_path: str | None = None

    if t == "link":
        if not url or not url.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="url is required when type is 'link'",
            )
        stored_url = url.strip()
    else:
        # type == "file"
        if file is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="file is required when type is 'file'",
            )
        data = await file.read()
        if not data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="uploaded file is empty",
            )
        suffix = Path(file.filename or "").suffix or ""
        from uuid import uuid4

        safe_name = f"{uuid4().hex}{suffix}"
        root = _materials_root()
        user_dir = root / str(current_user.id)
        user_dir.mkdir(parents=True, exist_ok=True)
        target = user_dir / safe_name
        with open(target, "wb") as f:
            f.write(data)
        # Store path relative to static root if possible, else absolute path
        static_dir = root.parent.parent  # app/static
        try:
            rel = target.relative_to(static_dir)
            stored_path = str(rel)
        except ValueError:
            stored_path = str(target)

    file_size = len(data) if t == "file" else None
    row = Material(
        title=title.strip(),
        description=description,
        type=t,
        url=stored_url,
        file_path=stored_path,
        file_size=file_size,
        source="user",
        owner_id=current_user.id,
        visibility=vis,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    return MaterialResponse.model_validate(row, from_attributes=True)


@router.get("", response_model=list[MaterialResponse])
async def list_materials(
    keyword: str | None = Query(default=None),
    type_filter: str | None = Query(default=None, alias="type", description="link or file"),
    visibility_filter: str | None = Query(default=None, alias="visibility", description="private or public"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialResponse]:
    """List materials visible to current user with optional keyword, type, visibility and pagination."""
    query = select(Material).where(
        or_(
            Material.owner_id == current_user.id,
            Material.visibility == "public",
        )
    )

    if type_filter and type_filter.strip().lower() in ("link", "file"):
        query = query.where(Material.type == type_filter.strip().lower())
    if visibility_filter and visibility_filter.strip().lower() in ("private", "public"):
        query = query.where(Material.visibility == visibility_filter.strip().lower())

    if keyword:
        kw = f"%{keyword}%"
        query = query.where(
            or_(
                Material.title.like(kw),
                Material.description.like(kw),
            )
        )

    query = query.order_by(Material.id)
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    res = await db.execute(query)
    rows = res.scalars().all()
    return [MaterialResponse.model_validate(r, from_attributes=True) for r in rows]


class FavoriteCreate(BaseModel):
    material_id: int


@router.post("/favorites", response_model=MaterialResponse)
async def add_favorite(
    body: FavoriteCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Add a material to current user's favorites and return material details."""
    # Ensure material exists and is visible to current user
    res_mat = await db.execute(
        select(Material).where(Material.id == body.material_id)
    )
    material = res_mat.scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found",
        )
    if material.owner_id != current_user.id and material.visibility != "public":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found for current user",
        )

    # Check if favorite already exists
    res_fav = await db.execute(
        select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.material_id == material.id,
        )
    )
    fav = res_fav.scalar_one_or_none()
    if fav is None:
        fav = Favorite(user_id=current_user.id, material_id=material.id)
        db.add(fav)
        await db.flush()

    return MaterialResponse.model_validate(material, from_attributes=True)


@router.get("/favorites", response_model=list[MaterialResponse])
async def list_favorites(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialResponse]:
    """List favorite materials for current user (material details)."""
    res = await db.execute(
        select(Material)
        .join(Favorite, Favorite.material_id == Material.id)
        .where(Favorite.user_id == current_user.id)
        .order_by(Favorite.id)
    )
    rows = res.scalars().all()
    return [MaterialResponse.model_validate(r, from_attributes=True) for r in rows]


@router.delete("/favorites/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_favorite(
    material_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a material from current user's favorites."""
    res = await db.execute(
        select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.material_id == material_id,
        )
    )
    fav = res.scalar_one_or_none()
    if fav is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Favorite not found",
        )
    await db.delete(fav)
    # Commit handled by get_db


def _material_visible_to_user(material: Material, user: User) -> bool:
    """Check if material is visible to user (own or public)."""
    if material.owner_id == user.id:
        return True
    return material.visibility == "public"


@router.get("/{material_id}", response_model=MaterialResponse)
async def get_material(
    material_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Get single material detail. Visible if own or public."""
    res = await db.execute(
        select(Material)
        .options(selectinload(Material.owner))
        .where(Material.id == material_id)
    )
    material = res.scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found",
        )
    if not _material_visible_to_user(material, current_user):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found",
        )
    return MaterialResponse(
        id=material.id,
        title=material.title,
        description=material.description,
        type=material.type,
        url=material.url,
        file_path=material.file_path,
        source=material.source,
        owner_id=material.owner_id,
        visibility=material.visibility,
        file_size=material.file_size,
        owner_name=material.owner.username if material.owner else None,
        created_at=material.created_at,
    )


@router.patch("/{material_id}", response_model=MaterialResponse)
async def update_material(
    material_id: int,
    body: MaterialPatch,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Update material. Only owner can update."""
    res = await db.execute(select(Material).where(Material.id == material_id))
    material = res.scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found",
        )
    if material.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owner can update this material",
        )

    if body.title is not None:
        t = body.title.strip()
        if not t:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="title cannot be empty",
            )
        material.title = t
    if body.description is not None:
        material.description = body.description
    if body.visibility is not None:
        vis = body.visibility.strip().lower()
        if vis not in ("private", "public"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="visibility must be 'private' or 'public'",
            )
        material.visibility = vis
    if body.url is not None and material.type == "link":
        material.url = body.url.strip() or None

    await db.flush()
    await db.refresh(material)
    return MaterialResponse.model_validate(material, from_attributes=True)


@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_material(
    material_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete material. Only owner or admin can delete."""
    res = await db.execute(select(Material).where(Material.id == material_id))
    material = res.scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found",
        )
    if material.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owner or admin can delete this material",
        )
    await db.delete(material)

