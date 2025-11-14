#Importing App and Database
from app import app, db
from models.admin import Admin

#Creating Database
with app.app_context():
    db.create_all()
    #Predefining Admin Superuser
    if not Admin.query.filter_by(username="admin").first():
        default_admin = Admin(username="admin", password="admin123")
        db.session.add(default_admin)
        db.session.commit()
        print("Default admin added.")