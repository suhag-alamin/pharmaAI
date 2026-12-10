from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.sales.repositories import SaleRepository
from app.modules.sales.schemas import SaleCreate, SaleListParams, SaleResponse
from app.modules.sales.services import SaleService

router = APIRouter(prefix="/api/v1/sales", tags=["sales"])


def get_sale_service(session: Annotated[AsyncSession, Depends(get_session)]) -> SaleService:
    return SaleService(SaleRepository(session))


SaleServiceDep = Annotated[SaleService, Depends(get_sale_service)]


@router.post("", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
async def record_sale(
    payload: SaleCreate,
    sale_service: SaleServiceDep,
    current_user: Annotated[User, Depends(get_current_user)],
) -> SaleResponse:
    return await sale_service.record_sale(payload, current_user)


@router.get("", response_model=list[SaleResponse])
async def list_sales(
    params: Annotated[SaleListParams, Query()],
    sale_service: SaleServiceDep,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[SaleResponse]:
    return await sale_service.list_sales(params)
