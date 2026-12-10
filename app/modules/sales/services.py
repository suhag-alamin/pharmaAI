from datetime import date
from decimal import Decimal

from app.exceptions import AppError, ConflictError, NotFoundError
from app.modules.auth.models import User
from app.modules.medicines.models import Medicine
from app.modules.sales.models import Sale
from app.modules.sales.repositories import SaleRepository
from app.modules.sales.schemas import SaleCreate, SaleListParams, SaleResponse

PRICE_PRECISION = Decimal("0.01")


class SaleService:
    def __init__(self, repository: SaleRepository) -> None:
        self.repository = repository

    async def record_sale(self, payload: SaleCreate, current_user: User) -> SaleResponse:
        medicine_record = await self.repository.get_medicine_for_update(payload.medicine_id)
        rejection = self._find_rejection(medicine_record, payload.quantity)
        if rejection is not None:
            await self.repository.rollback()
            raise rejection

        total_price = (medicine_record.price * payload.quantity).quantize(PRICE_PRECISION)
        medicine_name = medicine_record.name
        sale_record = await self.repository.create_sale(
            medicine_record=medicine_record,
            user_id=current_user.id,
            quantity=payload.quantity,
            customer_name=payload.customer_name,
            total_price=total_price,
        )
        return self._to_response(sale_record, medicine_name)

    async def list_sales(self, params: SaleListParams) -> list[SaleResponse]:
        sale_rows = await self.repository.get_sales(params)
        return [self._to_response(sale_record, name) for sale_record, name in sale_rows]

    @staticmethod
    def _find_rejection(medicine_record: Medicine | None, quantity: int) -> AppError | None:
        if medicine_record is None:
            return NotFoundError("Medicine not found")
        if medicine_record.expiry_date < date.today():
            return ConflictError("This medicine has expired and cannot be sold.")
        if quantity > medicine_record.stock_quantity:
            return ConflictError(
                f"Only {medicine_record.stock_quantity} units of "
                f"{medicine_record.name} are in stock."
            )
        return None

    @staticmethod
    def _to_response(sale_record: Sale, medicine_name: str) -> SaleResponse:
        return SaleResponse(
            id=sale_record.id,
            medicine_id=sale_record.medicine_id,
            medicine_name=medicine_name,
            user_id=sale_record.user_id,
            quantity=sale_record.quantity,
            customer_name=sale_record.customer_name,
            total_price=sale_record.total_price,
            sold_at=sale_record.sold_at,
        )
