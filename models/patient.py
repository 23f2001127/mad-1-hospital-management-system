#Patients Database
from . import db
class Patient(db.Model):
    __tablename__='patients'
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(100),nullable=False)
    age=db.Column(db.Integer,nullable=False)
    username=db.Column(db.String(50),unique=True,nullable=False)
    password=db.Column(db.String(100),nullable=False)
    contact=db.Column(db.Integer)
    address=db.Column(db.String(200))
    appointments=db.relationship('Appointment',backref='patient',lazy=True)
    is_blacklisted=db.Column(db.Boolean,default=False)