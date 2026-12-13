from sqlalchemy import text

from app.core.database import get_engine


def main():
    engine = get_engine()

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        value = result.scalar_one()

    if value == 1:
        print("SUCCESS: Connected to Neon PostgreSQL.")
        print("Database query executed successfully.")


if __name__ == "__main__":
    main()