"""Run on a trusted server to provision a new administrator."""
import getpass
import argparse
from sqlalchemy.exc import IntegrityError
from app.models import User
from app.schemas import UserCreate
from app.security import hasher
from app.database import SessionLocal


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=["admin","reviewer"], default="admin")
    role = parser.parse_args().role
    data = UserCreate(name=input("Full name: "), email=input("New staff email: "),
                      birth_date=input("Date of birth (YYYY-MM-DD): "), password=getpass.getpass("Password: "))
    with SessionLocal() as db:
        db.add(User(name=data.name, email=str(data.email).lower(), role=role,
                    birth_date=data.birth_date, hashed_password=hasher.hash(data.password)))
        try:
            db.commit()
        except IntegrityError:
            raise SystemExit("Email already belongs to an account. Choose a new admin email.")


if __name__ == "__main__":
    main()
