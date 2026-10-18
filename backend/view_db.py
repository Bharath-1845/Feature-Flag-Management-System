from sqlalchemy import select
from app.database.connection import SessionLocal
from app.models.user import User
from app.models.environment import Environment
from app.models.flag import Flag


def display_database_records():
    print("=" * 80)
    print("              POSTGRESQL DATABASE: SAVED RECORDS")
    print("=" * 80)

    db = SessionLocal()
    try:
        # 1. Fetch Users
        users = db.execute(select(User).order_by(User.id)).scalars().all()
        print(f"\n[TABLE: USERS] (Total: {len(users)})")
        print("-" * 80)
        print(f"{'ID':<5} | {'NAME':<20} | {'EMAIL':<30} | {'ROLE':<10} | {'ACTIVE':<6}")
        print("-" * 80)
        if not users:
            print("  (No users found)")
        for u in users:
            print(f"{u.id:<5} | {u.name[:18]:<20} | {u.email[:28]:<30} | {u.role:<10} | {str(u.is_active):<6}")
            print(f"      Hash snippet: {u.password_hash[:30]}... | Created: {u.created_at}")

        # 2. Fetch Environments
        environments = db.execute(select(Environment).order_by(Environment.id)).scalars().all()
        print(f"\n[TABLE: ENVIRONMENTS] (Total: {len(environments)})")
        print("-" * 80)
        print(f"{'ID':<5} | {'NAME':<20} | {'DESCRIPTION':<45}")
        print("-" * 80)
        if not environments:
            print("  (No environments found)")
        for env in environments:
            print(f"{env.id:<5} | {env.name:<20} | {(env.description or '')[:43]:<45}")

        # 3. Fetch Flags
        flags = db.execute(select(Flag).order_by(Flag.id)).scalars().all()
        print(f"\n[TABLE: FLAGS] (Total: {len(flags)})")
        print("-" * 80)
        print(f"{'ID':<5} | {'KEY':<25} | {'TYPE':<10} | {'ENABLED':<8} | {'DEFAULT VALUE'}")
        print("-" * 80)
        if not flags:
            print("  (No flags found yet - Flag CRUD is Milestone 3 / Week 3)")
        for f in flags:
            print(f"{f.id:<5} | {f.key:<25} | {f.type:<10} | {str(f.enabled):<8} | {f.default_value}")

    except Exception as exc:
        print(f"Error querying database: {exc}")
    finally:
        db.close()

    print("\n" + "=" * 80)


if __name__ == "__main__":
    display_database_records()
