import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.categories import Category
from app.models.donations import Donation
from app.models.transactions import BankAccount, Transaction
from app.models.users import User
from app.models.zakat import NisabRate, ZakatDisbursement, ZakatWalletConfig

ASNAF_CATEGORIES = [
    "Fuqara (Poor)",
    "Masakin (Needy)",
    "Amil (Administrators)",
    "Muallaf (New Muslims)",
    "Riqab (Captives / Relief)",
    "Gharimin (Debtors)",
    "Fi Sabilillah (Cause of Allah)",
    "Ibnus Sabil (Wayfarer)",
]


async def ensure_zakat_drive_and_config(db: AsyncSession) -> Tuple[Optional[Donation], ZakatWalletConfig]:
    cfg = (await db.execute(select(ZakatWalletConfig).order_by(ZakatWalletConfig.id.asc()))).scalars().first()

    drive: Optional[Donation] = None
    if cfg and cfg.zakat_drive_id:
        drive = (
            await db.execute(
                select(Donation).where(Donation.id == cfg.zakat_drive_id, Donation.is_deleted == False)
            )
        ).scalars().first()

    if not drive:
        stmt = (
            select(Donation)
            .outerjoin(Category, Donation.category_id == Category.id)
            .where(
                Donation.is_deleted == False,
                or_(Donation.title.ilike("%zakat%"), Category.category_name.ilike("%zakat%")),
            )
            .order_by(Donation.created_at.asc())
        )
        drive = (await db.execute(stmt)).scalars().first()

    if not drive:
        cat = (
            await db.execute(select(Category).where(Category.category_name.ilike("%zakat%")))
        ).scalars().first()
        if not cat:
            cat = Category(category_name="Zakat al-Mal", color="#006838", icon="volunteer_activism")
            db.add(cat)
            await db.flush()

        creator = (
            await db.execute(select(User).where(User.is_admin == True).order_by(User.id.asc()))
        ).scalars().first()
        if not creator:
            creator = (await db.execute(select(User).order_by(User.id.asc()))).scalars().first()

        if creator:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            drive = Donation(
                title="Jamia Zakat al-Mal Fund",
                slug=f"jamia-zakat-al-mal-{uuid.uuid4().hex[:5]}",
                description="Dedicated Sharia-compliant Zakat al-Mal collection fund managed by Jamia Mosque Nairobi Committee for the eight Quranic Asnaf categories.",
                paybill_number=settings.MPESA_SHORTCODE or "150770",
                account_name="JamiaZakat",
                account_number="JamiaZakat",
                category_id=cat.id,
                target_amount=10000000.00,
                start_date=now,
                end_date=now + timedelta(days=3650),
                status="Active",
                created_by_id=creator.id,
                is_featured=True,
                image_urls=[],
            )
            db.add(drive)
            await db.flush()

    if not cfg:
        cfg = ZakatWalletConfig(
            paybill_number=(drive.paybill_number if drive else settings.MPESA_SHORTCODE) or "150770",
            account_reference=(drive.account_name if drive else "JamiaZakat") or "JamiaZakat",
            zakat_drive_id=drive.id if drive else None,
            annual_target=float(drive.target_amount) if drive else 10000000.0,
            notes="All Zakat contributions are ring-fenced and distributed exclusively to the eight Asnaf beneficiaries.",
        )
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    elif drive and cfg.zakat_drive_id != drive.id:
        cfg.zakat_drive_id = drive.id
        await db.commit()
        await db.refresh(cfg)

    return drive, cfg


def _zakat_tx_filter(zakat_drive_ids: List[uuid.UUID]):
    clauses = [
        Transaction.account_name.ilike("%zakat%"),
        Donation.title.ilike("%zakat%"),
        Category.category_name.ilike("%zakat%"),
    ]
    if zakat_drive_ids:
        clauses.append(Transaction.donation_id.in_(zakat_drive_ids))
    return or_(*clauses)


async def get_zakat_drive_ids(db: AsyncSession, primary_drive: Optional[Donation]) -> List[uuid.UUID]:
    stmt = (
        select(Donation.id)
        .outerjoin(Category, Donation.category_id == Category.id)
        .where(or_(Donation.title.ilike("%zakat%"), Category.category_name.ilike("%zakat%")))
    )
    ids = list((await db.execute(stmt)).scalars().all())
    if primary_drive and primary_drive.id not in ids:
        ids.append(primary_drive.id)
    return ids


async def list_zakat_transactions(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    status_filter: Optional[str] = None,
    payment_method: Optional[str] = None,
    search: Optional[str] = None,
) -> Tuple[List[Transaction], int]:
    drive, _ = await ensure_zakat_drive_and_config(db)
    z_ids = await get_zakat_drive_ids(db, drive)
    base_cond = _zakat_tx_filter(z_ids)

    stmt = (
        select(Transaction)
        .options(selectinload(Transaction.donation))
        .outerjoin(Donation, Transaction.donation_id == Donation.id)
        .outerjoin(Category, Donation.category_id == Category.id)
        .where(base_cond)
    )
    cnt_stmt = (
        select(func.count(Transaction.id))
        .outerjoin(Donation, Transaction.donation_id == Donation.id)
        .outerjoin(Category, Donation.category_id == Category.id)
        .where(base_cond)
    )

    if status_filter:
        stmt = stmt.where(Transaction.payment_status == status_filter)
        cnt_stmt = cnt_stmt.where(Transaction.payment_status == status_filter)
    if payment_method:
        stmt = stmt.where(Transaction.payment_method == payment_method)
        cnt_stmt = cnt_stmt.where(Transaction.payment_method == payment_method)
    if search:
        s_cond = or_(
            Transaction.account_name.ilike(f"%{search}%"),
            Transaction.account_number.ilike(f"%{search}%"),
            Transaction.transaction_reference.ilike(f"%{search}%"),
            Transaction.mpesa_receipt.ilike(f"%{search}%"),
        )
        stmt = stmt.where(s_cond)
        cnt_stmt = cnt_stmt.where(s_cond)

    total = (await db.execute(cnt_stmt)).scalar_one() or 0
    rows = (
        await db.execute(stmt.order_by(Transaction.donated_at.desc()).offset(skip).limit(limit))
    ).scalars().all()
    return list(rows), total


async def get_zakat_wallet_summary(db: AsyncSession) -> Dict[str, Any]:
    drive, cfg = await ensure_zakat_drive_and_config(db)
    z_ids = await get_zakat_drive_ids(db, drive)

    tx_stmt = (
        select(Transaction)
        .outerjoin(Donation, Transaction.donation_id == Donation.id)
        .outerjoin(Category, Donation.category_id == Category.id)
        .where(_zakat_tx_filter(z_ids))
    )
    all_tx = list((await db.execute(tx_stmt)).scalars().all())
    all_disb = list(
        (await db.execute(select(ZakatDisbursement).order_by(ZakatDisbursement.disbursed_at.desc()))).scalars().all()
    )
    nisab = (await db.execute(select(NisabRate).order_by(NisabRate.updated_at.desc()))).scalars().first()
    bank = await db.get(BankAccount, cfg.bank_account_id) if cfg.bank_account_id else None

    total_collected = 0.0
    total_pending = 0.0
    completed_count = 0
    pending_count = 0
    donors = set()
    method_totals: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"total": 0.0, "count": 0})
    month_buckets: Dict[str, Dict[str, float]] = defaultdict(lambda: {"collected": 0.0, "disbursed": 0.0})

    for tx in all_tx:
        amt = float(tx.amount or 0)
        st = (tx.payment_status or "").strip()
        if st == "Completed":
            total_collected += amt
            completed_count += 1
            m_key = tx.payment_method or "Other"
            method_totals[m_key]["total"] += amt
            method_totals[m_key]["count"] += 1
            if tx.donated_at:
                month_buckets[tx.donated_at.strftime("%Y-%m")]["collected"] += amt
            donor_key = str(tx.user_id) if tx.user_id else (tx.account_number or tx.account_name or str(tx.id))
            donors.add(donor_key)
        elif st == "Pending":
            total_pending += amt
            pending_count += 1

    total_disbursed = 0.0
    asnaf_totals: Dict[str, Dict[str, Any]] = {cat: {"category": cat, "total": 0.0, "count": 0} for cat in ASNAF_CATEGORIES}
    for d in all_disb:
        amt = float(d.amount or 0)
        total_disbursed += amt
        cat = d.asnaf_category or "Fuqara (Poor)"
        if cat not in asnaf_totals:
            asnaf_totals[cat] = {"category": cat, "total": 0.0, "count": 0}
        asnaf_totals[cat]["total"] += amt
        asnaf_totals[cat]["count"] += 1
        if d.disbursed_at:
            month_buckets[d.disbursed_at.strftime("%Y-%m")]["disbursed"] += amt

    now = datetime.now(timezone.utc)
    recent_months = []
    for i in range(5, -1, -1):
        dt = (now.replace(day=1) - timedelta(days=28 * i)).replace(day=1)
        ym = dt.strftime("%Y-%m")
        recent_months.append({
            "month": dt.strftime("%b %Y"),
            "ym": ym,
            "collected": round(month_buckets[ym]["collected"], 2),
            "disbursed": round(month_buckets[ym]["disbursed"], 2),
        })

    return {
        "total_collected": round(total_collected, 2),
        "total_pending": round(total_pending, 2),
        "total_disbursed": round(total_disbursed, 2),
        "available_balance": round(total_collected - total_disbursed, 2),
        "completed_count": completed_count,
        "pending_count": pending_count,
        "donor_count": len(donors),
        "annual_target": float(cfg.annual_target or 0),
        "by_method": [{"method": k, "total": round(v["total"], 2), "count": v["count"]} for k, v in method_totals.items()],
        "by_asnaf": [{"category": v["category"], "total": round(v["total"], 2), "count": v["count"]} for v in asnaf_totals.values()],
        "monthly_trend": recent_months,
        "asnaf_categories": ASNAF_CATEGORIES,
        "wallet_config": {
            "id": cfg.id,
            "paybill_number": cfg.paybill_number,
            "account_reference": cfg.account_reference,
            "bank_account_id": str(cfg.bank_account_id) if cfg.bank_account_id else None,
            "bank_account_label": f"{bank.bank_name} ({bank.account_number})" if bank else None,
            "zakat_drive_id": str(drive.id) if drive else None,
            "zakat_drive_title": drive.title if drive else "Jamia Zakat al-Mal Fund",
            "annual_target": float(cfg.annual_target or 0),
            "notes": cfg.notes,
        },
        "nisab_rate": {
            "id": str(nisab.id),
            "gold_price_per_gram": float(nisab.gold_price_per_gram),
            "silver_price_per_gram": float(nisab.silver_price_per_gram),
            "currency": nisab.currency,
            "updated_at": nisab.updated_at.isoformat() if nisab.updated_at else None,
        } if nisab else None,
    }
