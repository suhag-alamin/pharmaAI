import uuid

from sqlalchemy.exc import IntegrityError

from app.exceptions import ConflictError, NotFoundError
from app.modules.medicines.models import Medicine
from app.modules.medicines.repositories import MedicineRepository
from app.modules.medicines.schemas import (
    MedicineCreate,
    MedicineListParams,
    MedicineUpdate,
)


class MedicineService:
    def __init__(self, repository: MedicineRepository) -> None:
        self.repository = repository

    async def create_medicine(self, payload: MedicineCreate) -> Medicine:
        return await self.repository.create(payload.model_dump())

    async def list_medicines(self, params: MedicineListParams) -> list[Medicine]:
        return await self.repository.get_all(params)

    async def get_medicine(self, medicine_id: uuid.UUID) -> Medicine:
        medicine_record = await self.repository.get_by_id(medicine_id)
        if medicine_record is None:
            raise NotFoundError("Medicine not found")
        return medicine_record

    async def update_medicine(self, medicine_id: uuid.UUID, payload: MedicineUpdate) -> Medicine:
        medicine_record = await self.get_medicine(medicine_id)
        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            return medicine_record
        return await self.repository.update(medicine_record, changes)

    async def delete_medicine(self, medicine_id: uuid.UUID) -> None:
        medicine_record = await self.get_medicine(medicine_id)
        try:
            await self.repository.delete(medicine_record)
        except IntegrityError:
            await self.repository.session.rollback()
            raise ConflictError("This medicine has sales records and cannot be deleted.")
