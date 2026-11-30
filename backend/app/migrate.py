"""Run once per release before starting API workers."""
from sqlalchemy import inspect, text
from app.database import Base, engine
from app import models


def migrate():
    with engine.begin() as conn:
        Base.metadata.create_all(conn)
        if "birth_date" not in {c["name"] for c in inspect(conn).get_columns("users")}:
            conn.execute(text("ALTER TABLE users ADD COLUMN birth_date DATE"))
        for table, name, declaration in [
            ("jobs","duration","VARCHAR(16)"),
            ("worker_profiles","category","VARCHAR(60) NOT NULL DEFAULT 'Other'"),
            ("worker_profiles","listed","BOOLEAN NOT NULL DEFAULT TRUE"),
            ("worker_profiles","availability","VARCHAR(80) NOT NULL DEFAULT ''"),
        ]:
            if name not in {col["name"] for col in inspect(conn).get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}"))
        # A collision requires operator review. Never silently merge accounts or applications.
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_user_email_ci ON users (lower(email))"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_job_applicant ON job_applications (job_id, applicant_id)"))


if __name__ == "__main__":
    migrate()
