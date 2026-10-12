
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models.environment import Environment


def main():
    with SessionLocal() as db:
        environment = db.scalar(
            select(Environment).where(
                Environment.name == "Development"
            )
        )

        if environment is None:
            environment = Environment(
                name="Development",
                description="Development environment for testing feature flags",
            )
            db.add(environment)
            db.commit()
            db.refresh(environment)

        print("Sample record verified:")
        print("ID:", environment.id)
        print("Name:", environment.name)
        print("Description:", environment.description)


if __name__ == "__main__":
    main()
