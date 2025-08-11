# setup.py

from app import app, db, user_datastore, hash_password, hash_email
from app import User, Role

def setup_admin():
    with app.app_context():
        db.create_all()
        hashed_email = hash_email("admin@harboursafe.local")
        existing_user = User.query.filter_by(email=hashed_email).first()
        if not existing_user:
            print("Creating default admin user...")
            user = user_datastore.create_user(
                email=hashed_email,
                password=hash_password("admin123")
            )
            role = user_datastore.find_or_create_role(name="HarbourAdmin")
            user_datastore.add_role_to_user(user, role)
            db.session.commit()
        else:
            print("Admin user already exists.")

if __name__ == "__main__":
    setup_admin()
