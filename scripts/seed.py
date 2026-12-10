import asyncio
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, engine
from app.modules.auth.models import User
from app.modules.auth.services import password_hasher
from app.modules.medicines.models import Medicine


@dataclass(frozen=True)
class UserSeed:
    email: str
    name: str
    password: str
    role: str


@dataclass(frozen=True)
class MedicineSeed:
    name: str
    generic_name: str
    category: str
    manufacturer: str
    price: str
    stock_quantity: int
    expiry_offset_days: int
    requires_prescription: bool


USER_SEEDS = (
    UserSeed("admin@pharmaai.com", "Dr. Karim", "admin123", "admin"),
    UserSeed("staff@pharmaai.com", "Rahim", "staff123", "staff"),
)

MEDICINE_SEEDS = (
    MedicineSeed("Napa", "Paracetamol 500mg", "painkiller", "Beximco", "2", 200, 420, False),
    MedicineSeed("Napa Extra", "Paracetamol 500mg + Caffeine 65mg", "painkiller", "Beximco", "3", 150, 12, False),
    MedicineSeed("Ace Plus", "Paracetamol 500mg + Caffeine 65mg", "painkiller", "Square", "3", 120, 380, False),
    MedicineSeed("Seclo 20", "Omeprazole 20mg", "antacid", "Square", "6", 140, 540, False),
    MedicineSeed("Maxpro 20", "Esomeprazole 20mg", "antacid", "Renata", "7", 90, 300, False),
    MedicineSeed("Sergel 20", "Esomeprazole 20mg", "antacid", "Healthcare", "8", 75, 610, False),
    MedicineSeed("Losectil 20", "Omeprazole 20mg", "antacid", "Eskayef", "6", 60, 220, False),
    MedicineSeed("Amoxil 500", "Amoxicillin 500mg", "antibiotic", "Beximco", "12", 80, 260, True),
    MedicineSeed("Zimax 500", "Azithromycin 500mg", "antibiotic", "Square", "55", 30, 21, True),
    MedicineSeed("Ciprocin 500", "Ciprofloxacin 500mg", "antibiotic", "Square", "18", 25, -45, True),
    MedicineSeed("Monas 10", "Montelukast 10mg", "antiallergic", "Acme", "20", 45, 330, True),
    MedicineSeed("Fexo 120", "Fexofenadine 120mg", "antihistamine", "Square", "10", 65, 480, False),
    MedicineSeed("Trefgor", "Domperidone 10mg", "gastrointestinal", "Aristopharma", "4", 40, -12, False),
    MedicineSeed("Emistat", "Ondansetron 4mg", "gastrointestinal", "Beximco", "5", 8, 150, False),
    MedicineSeed("Neurodin", "Vitamin B complex", "vitamin", "Renata", "4", 100, 700, False),
    MedicineSeed("Calbo-D", "Calcium + Vitamin D3", "vitamin", "Square", "6", 110, 450, False),
    MedicineSeed("Losartan 50", "Losartan Potassium 50mg", "antihypertensive", "Square", "7", 70, 390, True),
    MedicineSeed("Amlodipine 5", "Amlodipine 5mg", "antihypertensive", "Beximco", "3", 90, 520, True),
    MedicineSeed("Metformin 500", "Metformin 500mg", "antidiabetic", "Square", "3", 130, 410, True),
    MedicineSeed("Insulin Mixtard", "Human Insulin 30/70 (10ml vial)", "antidiabetic", "Novo Nordisk", "480", 5, 27, True),
    MedicineSeed("Flagyl 400", "Metronidazole 400mg", "antibiotic", "Sanofi", "4", 55, 8, True),
    MedicineSeed("Orsalit", "Oral Rehydration Salt", "rehydration", "Square", "5", 190, 18, False),
    MedicineSeed("Antacid Plus", "Aluminium + Magnesium Hydroxide", "antacid", "Square", "2", 35, -90, False),
)


def build_user_records(missing_emails: set[str]) -> list[User]:
    return [
        User(
            email=user_seed.email,
            name=user_seed.name,
            password_hash=password_hasher.hash(user_seed.password),
            role=user_seed.role,
        )
        for user_seed in USER_SEEDS
        if user_seed.email in missing_emails
    ]


def build_medicine_records(missing_names: set[str], today: date) -> list[Medicine]:
    return [
        Medicine(
            name=medicine_seed.name,
            generic_name=medicine_seed.generic_name,
            category=medicine_seed.category,
            manufacturer=medicine_seed.manufacturer,
            price=Decimal(medicine_seed.price),
            stock_quantity=medicine_seed.stock_quantity,
            expiry_date=today + timedelta(days=medicine_seed.expiry_offset_days),
            requires_prescription=medicine_seed.requires_prescription,
        )
        for medicine_seed in MEDICINE_SEEDS
        if medicine_seed.name in missing_names
    ]


async def seed_users(session: AsyncSession) -> tuple[int, int]:
    existing_emails = set((await session.scalars(select(User.email))).all())
    wanted_emails = {user_seed.email for user_seed in USER_SEEDS}
    new_users = build_user_records(wanted_emails - existing_emails)
    session.add_all(new_users)
    return len(new_users), len(wanted_emails) - len(new_users)


async def seed_medicines(session: AsyncSession) -> tuple[int, int]:
    existing_names = set((await session.scalars(select(Medicine.name))).all())
    wanted_names = {medicine_seed.name for medicine_seed in MEDICINE_SEEDS}
    new_medicines = build_medicine_records(wanted_names - existing_names, date.today())
    session.add_all(new_medicines)
    return len(new_medicines), len(wanted_names) - len(new_medicines)


async def run_seed() -> None:
    try:
        async with async_session_factory() as session:
            users_created, users_skipped = await seed_users(session)
            medicines_created, medicines_skipped = await seed_medicines(session)
            await session.commit()
    finally:
        await engine.dispose()

    print(f"users: {users_created} created, {users_skipped} skipped")
    print(f"medicines: {medicines_created} created, {medicines_skipped} skipped")


def main() -> None:
    asyncio.run(run_seed())


if __name__ == "__main__":
    main()
