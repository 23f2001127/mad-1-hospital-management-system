#Doctors Database
from . import db
class Doctor(db.Model):
    __tablename__='doctors'
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(100),nullable=False)
    age=db.Column(db.Integer,nullable=False)
    username=db.Column(db.String(50),unique=True,nullable=False)
    password=db.Column(db.String(100),nullable=False)
    specialization_id=db.Column(db.Integer,db.ForeignKey('departments.id'))
    availability=db.relationship('Availability', backref='doctor', lazy=True)
    appointments=db.relationship('Appointment',backref='doctor',lazy=True)
    is_blacklisted=db.Column(db.Boolean,default=False)