from typing import Dict, Any, List
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.transactions import Transaction
from app.models.donations import Donation
from app.models.categories import Category

class AnalyticsRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_overview_totals(self) -> Dict[str, float]:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)

        total_stmt = select(func.coalesce(func.sum(Transaction.amount), 0.0)).where(Transaction.payment_status == "Completed")
        week_stmt = select(func.coalesce(func.sum(Transaction.amount), 0.0)).where(
            Transaction.payment_status == "Completed",
            Transaction.donated_at >= week_ago
        )
        month_stmt = select(func.coalesce(func.sum(Transaction.amount), 0.0)).where(
            Transaction.payment_status == "Completed",
            Transaction.donated_at >= month_ago
        )

        total = (await self.db.execute(total_stmt)).scalar_one()
        week = (await self.db.execute(week_stmt)).scalar_one()
        month = (await self.db.execute(month_stmt)).scalar_one()

        return {
            "total_collected": float(total),
            "total_collected_week": float(week),
            "total_collected_month": float(month),
        }

    async def get_donation_trends(self, period: str = "week") -> List[Dict[str, Any]]:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        days = 7 if period == "week" else (30 if period == "month" else 365)
        start_date = now - timedelta(days=days)

        stmt = (
            select(
                func.date(Transaction.donated_at).label("d"),
                func.coalesce(func.sum(Transaction.amount), 0.0).label("tot")
            )
            .where(
                Transaction.payment_status == "Completed",
                Transaction.donated_at >= start_date
            )
            .group_by(func.date(Transaction.donated_at))
            .order_by(func.date(Transaction.donated_at))
        )
        res = await self.db.execute(stmt)
        data_by_date = {str(r[0]): float(r[1]) for r in res.all()}

        trends = []
        if period == "week":
            for i in range(7):
                dt = (now - timedelta(days=6 - i)).date()
                key = str(dt)
                trends.append({"name": dt.strftime("%a"), "amount": data_by_date.get(key, 0.0)})
        elif period == "month":
            for i in range(30):
                dt = (now - timedelta(days=29 - i)).date()
                key = str(dt)
                trends.append({"name": dt.strftime("%d %b"), "amount": data_by_date.get(key, 0.0)})
        else:
            monthly: Dict[str, float] = {}
            for k, v in data_by_date.items():
                ym = k[:7]
                monthly[ym] = monthly.get(ym, 0.0) + v
            y, m = now.year, now.month
            months: List[tuple[int, int]] = []
            for _ in range(12):
                months.append((y, m))
                m -= 1
                if m == 0:
                    m, y = 12, y - 1
            for yr, mo in reversed(months):
                key = f"{yr:04d}-{mo:02d}"
                label = datetime(yr, mo, 1).strftime("%b %y")
                trends.append({"name": label, "amount": round(monthly.get(key, 0.0), 2)})
        return trends

    async def get_category_breakdown(self) -> List[Dict[str, Any]]:
        stmt = (
            select(Category.category_name, Category.color, func.coalesce(func.sum(Transaction.amount), 0.0))
            .join(Donation, Donation.category_id == Category.id)
            .join(Transaction, Transaction.donation_id == Donation.id)
            .where(Transaction.payment_status == "Completed")
            .group_by(Category.id, Category.category_name, Category.color)
        )
        result = await self.db.execute(stmt)
        return [{"category_name": r[0], "color": r[1], "total_amount": float(r[2])} for r in result.all()]

