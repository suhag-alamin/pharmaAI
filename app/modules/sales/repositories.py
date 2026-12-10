import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.medicines.models import Medicine
from app.modules.sales.models import Sale
from app.modules.sales.schemas import SaleListParams


def _start_of_day(day_value: date) -> datetime:
    return datetime.combine(day_value, time.min, tzinfo=UTC)


class SaleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_medicine_for_update(self, medicine_id: uuid.UUID) -> Medicine | None:
        result = await self.session.execute(
            select(Medicine).where(Medicine.id == medicine_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def create_sale(
        self,
        medicine_record: Medicine,
        user_id: uuid.UUID,
        quantity: int,
        customer_name: str | None,
        total_price: Decimal,
    ) -> Sale:
        medicine_record.stock_quantity -= quantity
        sale_record = Sale(
            medicine_id=medicine_record.id,
            user_id=user_id,
            quantity=quantity,
            customer_name=customer_name,
            total_price=total_price,
        )
        self.session.add(sale_record)
        await self.session.commit()
        await self.session.refresh(sale_record)
        return sale_record

    async def get_sales(self, params: SaleListParams) -> list[tuple[Sale, str]]:
        query = (
            select(Sale, Medicine.name)
            .join(Medicine, Sale.medicine_id == Medicine.id)
            .order_by(Sale.sold_at.desc())
        )
        if params.medicine_id:
            query = query.where(Sale.medicine_id == params.medicine_id)
        if params.date_from:
            query = query.where(Sale.sold_at >= _start_of_day(params.date_from))
        if params.date_to:
            query = query.where(Sale.sold_at < _start_of_day(params.date_to) + timedelta(days=1))
        result = await self.session.execute(query)
        return [(sale_record, medicine_name) for sale_record, medicine_name in result.all()]

    async def rollback(self) -> None:
        await self.session.rollback()
