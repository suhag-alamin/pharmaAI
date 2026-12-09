import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.medicines.models import Medicine
from app.modules.medicines.schemas import MedicineListParams


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class MedicineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, values: dict[str, Any]) -> Medicine:
        medicine_record = Medicine(**values)
        self.session.add(medicine_record)
        await self.session.commit()
        await self.session.refresh(medicine_record)
        return medicine_record

    async def get_by_id(self, medicine_id: uuid.UUID) -> Medicine | None:
        return await self.session.get(Medicine, medicine_id)

    async def get_all(self, params: MedicineListParams) -> list[Medicine]:
        query = select(Medicine).order_by(Medicine.name)
        if params.category:
            query = query.where(func.lower(Medicine.category) == params.category.lower())
        if params.search:
            pattern = f"%{_escape_like(params.search)}%"
            query = query.where(
                or_(
                    Medicine.name.ilike(pattern, escape="\\"),
                    Medicine.generic_name.ilike(pattern, escape="\\"),
                )
            )
        if params.expiry_before:
            query = query.where(Medicine.expiry_date < params.expiry_before)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update(self, medicine_record: Medicine, changes: dict[str, Any]) -> Medicine:
        for field_name, field_value in changes.items():
            setattr(medicine_record, field_name, field_value)
        await self.session.commit()
        await self.session.refresh(medicine_record)
        return medicine_record

    async def delete(self, medicine_record: Medicine) -> None:
        await self.session.delete(medicine_record)
        await self.session.commit()
