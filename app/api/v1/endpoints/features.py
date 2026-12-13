from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.repositories.content_repo import FeatureRepository
from app.models.core_config import AppFeature
from app.schemas.v1.core_config import AppFeatureResponse, AppFeatureCreate, AppFeatureUpdate

router = APIRouter()

DEFAULT_FEATURES = [
    (
        "itikaf_connect",
        True,
        "Enable native Itikaf Connect registration widget & digital pass in the mobile app",
    ),
    (
        "friday_bulletin",
        True,
        "Show Friday Bulletin quick-access widget on the mobile app home screen",
    ),
    (
        "require_email_verification",
        False,
        "Require brand-new email/password signups to verify email before syncing (enable after v2.0.3 is live)",
    ),
]


async def _ensure_default_features(db: AsyncSession) -> None:
    repo = FeatureRepository(db)
    added = False
    for name, is_active, desc in DEFAULT_FEATURES:
        if not await repo.get_by_name(name):
            db.add(AppFeature(name=name, is_active=is_active, description=desc))
            added = True
    if added:
        await db.commit()


@router.get("/", response_model=List[AppFeatureResponse])
async def list_features(db: AsyncSession = Depends(get_db)):
    await _ensure_default_features(db)
    return await FeatureRepository(db).list_all()


@router.post("/", response_model=AppFeatureResponse, status_code=status.HTTP_201_CREATED)
async def create_feature(data: AppFeatureCreate, current_user=Depends(require_permission("features.manage")), db: AsyncSession = Depends(get_db)):
    repo = FeatureRepository(db)
    if await repo.get_by_name(data.name):
        raise HTTPException(status_code=400, detail="Feature already exists")
    f = AppFeature(**data.model_dump())
    created = await repo.create(f)
    await db.commit()
    return created


@router.put("/{id}", response_model=AppFeatureResponse)
@router.put("/{id}/", response_model=AppFeatureResponse)
@router.patch("/{id}", response_model=AppFeatureResponse)
@router.patch("/{id}/", response_model=AppFeatureResponse)
async def update_feature(id: int, data: AppFeatureUpdate, current_user=Depends(require_permission("features.manage")), db: AsyncSession = Depends(get_db)):
    f = await FeatureRepository(db).get_by_id(id)
    if not f:
        raise HTTPException(status_code=404, detail="Feature not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(f, k, v)
    await db.commit()
    return f
