import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.modules.auth.dependencies import get_current_user, require_admin
from app.modules.auth.models import User
from app.modules.medicines.models import Medicine
from app.modules.medicines.repositories import MedicineRepository
from app.modules.medicines.schemas import (
    MedicineCreate,
    MedicineListParams,
    MedicineResponse,
    MedicineUpdate,
)
from app.modules.medicines.services import MedicineService

router = APIRouter(prefix="/api/v1/medicines", tags=["medicines"])


def get_medicine_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MedicineService:
    return MedicineService(MedicineRepository(session))


MedicineServiceDep = Annotated[MedicineService, Depends(get_medicine_service)]


@router.post("", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
async def create_medicine(
    payload: MedicineCreate,
    medicine_service: MedicineServiceDep,
    admin_user: Annotated[User, Depends(require_admin)],
) -> Medicine:
    return await medicine_service.create_medicine(payload)


@router.get("", response_model=list[MedicineResponse])
async def list_medicines(
    params: Annotated[MedicineListParams, Query()],
    medicine_service: MedicineServiceDep,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[Medicine]:
    return await medicine_service.list_medicines(params)


@router.get("/{medicine_id}", response_model=MedicineResponse)
async def get_medicine(
    medicine_id: uuid.UUID,
    medicine_service: MedicineServiceDep,
    current_user: Annotated[User, Depends(get_current_user)],
) -> Medicine:
    return await medicine_service.get_medicine(medicine_id)


@router.put("/{medicine_id}", response_model=MedicineResponse)
async def update_medicine(
    medicine_id: uuid.UUID,
    payload: MedicineUpdate,
    medicine_service: MedicineServiceDep,
    admin_user: Annotated[User, Depends(require_admin)],
) -> Medicine:
    return await medicine_service.update_medicine(medicine_id, payload)


@router.delete("/{medicine_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_medicine(
    medicine_id: uuid.UUID,
    medicine_service: MedicineServiceDep,
    admin_user: Annotated[User, Depends(require_admin)],
) -> Response:
    await medicine_service.delete_medicine(medicine_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
