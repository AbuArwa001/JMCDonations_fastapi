import uuid
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.repositories.base import BaseRepository
from app.models.categories import Category
from app.models.donations import Donation

class CategoryRepository(BaseRepository[Category]):
    def __init__(self, db: AsyncSession):
        super().__init__(Category, db)

    async def get_by_name(self, name: str) -> Optional[Category]:
        stmt = select(Category).where(Category.category_name == name)
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def list_all(self) -> List[Category]:
        stmt = select(Category).order_by(Category.category_name)
        result = await self.db.execute(stmt)
        cats = list(result.scalars().all())
        count_stmt = (
            select(Donation.category_id, func.count(Donation.id))
            .where(Donation.is_deleted == False)
            .group_by(Donation.category_id)
        )
        counts = dict((await self.db.execute(count_stmt)).all())
        for c in cats:
            c.donations_count = counts.get(c.id, 0)
        return cats

    async def get_by_id_with_count(self, id: uuid.UUID) -> Optional[Category]:
        cat = await self.get_by_id(id)
        if cat:
            cnt_stmt = select(func.count(Donation.id)).where(Donation.category_id == id, Donation.is_deleted == False)
            cat.donations_count = (await self.db.execute(cnt_stmt)).scalar() or 0
        return cat

