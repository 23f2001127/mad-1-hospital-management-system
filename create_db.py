#Importing App and Database
from werkzeug.security import generate_password_hash
from app import app, db
from models.admin import Admin

#Creating Database
with app.app_context():
    db.create_all()
    #Predefining Admin Superuser
    if not Admin.query.filter_by(username="admin").first():
        hashed_pw=generate_password_hash("admin123")
        default_admin=Admin(username="admin", password=hashed_pw)
        db.session.add(default_admin)
        db.session.commit()
        print("Default admin added.")