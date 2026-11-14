from sqlalchemy import create_engine, inspect, text

DATABASE_URL = "sqlite:///./student_events.db"

engine = create_engine(DATABASE_URL)

with engine.begin() as connection:
    inspector = inspect(connection)

    columns = [
        column["name"]
        for column in inspector.get_columns("events")
    ]

    if "location" not in columns:
        connection.execute(
            text(
                "ALTER TABLE events "
                "ADD COLUMN location VARCHAR(200)"
            )
        )
        print("Поле location успешно добавлено")
    else:
        print("Поле location уже существует")
