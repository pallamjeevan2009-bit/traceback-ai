from sqlalchemy.orm import Session

from app.ai.vision import CATEGORIES
from app.models import Category, Organization, User
from app.security.auth import hash_password

CATEGORY_DESCRIPTIONS = {
    "Mobile Phones": "Smartphones, feature phones, and cellular devices",
    "Laptops": "Notebooks, MacBooks, ultrabooks, and tablets",
    "Wallets": "Wallets, cardholders, purses, and billfolds",
    "Identity Cards": "Student IDs, employee badges, driver licenses, passports",
    "Books": "Textbooks, notebooks, novels, and planners",
    "Bags": "Backpacks, messenger bags, handbags, luggage",
    "Watches": "Analog, digital, and smartwatches",
    "Jewellery": "Rings, necklaces, bracelets, earrings",
    "Keys": "House keys, car key fobs, keychains",
    "Electronic Accessories": "Earbuds, chargers, power banks, mice, cables",
    "Clothing": "Jackets, hoodies, scarves, glasses, caps",
    "Documents": "Certificates, folders, legal/academic paperwork",
    "Other": "Miscellaneous personal items",
}


def seed_database(db: Session) -> None:
    # 1. Seed Categories
    for cat_name in CATEGORIES:
        if not db.query(Category).filter(Category.name == cat_name).first():
            db.add(
                Category(
                    name=cat_name,
                    description=CATEGORY_DESCRIPTIONS.get(cat_name, ""),
                )
            )
    db.commit()

    # 2. Seed Sample University Organization
    org = (
        db.query(Organization)
        .filter(Organization.organization_name == "Metro State University")
        .first()
    )
    if not org:
        org = Organization(
            organization_name="Metro State University",
            organization_type="university",
            address="100 University Ave, Central Campus",
            city="Metro City",
            contact_email="lostandfound@metrostate.edu",
        )
        db.add(org)
        db.commit()
        db.refresh(org)

    # 3. Seed Demo Accounts for the 4 Roles (idempotent)
    demo_users = [
        {
            "full_name": "Alex Morgan (Admin)",
            "email": "admin@traceback.ai",
            "phone": "+1-555-0100",
            "password": "Password123!",
            "role": "admin",
            "organization_id": None,
        },
        {
            "full_name": "Jordan Lee (Campus Manager)",
            "email": "org@traceback.ai",
            "phone": "+1-555-0101",
            "password": "Password123!",
            "role": "org_manager",
            "organization_id": org.id,
        },
        {
            "full_name": "Sam Rivera (Recovery Agent)",
            "email": "agent@traceback.ai",
            "phone": "+1-555-0102",
            "password": "Password123!",
            "role": "recovery_agent",
            "organization_id": org.id,
        },
        {
            "full_name": "Maya Patel (Student)",
            "email": "student@traceback.ai",
            "phone": "+1-555-0103",
            "password": "Password123!",
            "role": "user",
            "organization_id": org.id,
        },
    ]

    for u in demo_users:
        if not db.query(User).filter(User.email == u["email"]).first():
            db.add(
                User(
                    full_name=u["full_name"],
                    email=u["email"],
                    phone=u["phone"],
                    password_hash=hash_password(u["password"]),
                    role=u["role"],
                    organization_id=u["organization_id"],
                    email_verified=True,
                )
            )
    db.commit()


if __name__ == "__main__":
    from app.database.session import SessionLocal, init_db

    init_db()
    session = SessionLocal()
    try:
        seed_database(session)
        print("Database seeded successfully.")
    finally:
        session.close()
