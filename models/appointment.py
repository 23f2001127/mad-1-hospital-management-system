#Appointments Database
from . import db
class Appointment(db.Model):
    __tablename__='appointments'
    id=db.Column(db.Integer,primary_key=True)
    patient_id=db.Column(db.Integer,db.ForeignKey('patients.id'),nullable=False)
    doctor_id=db.Column(db.Integer,db.ForeignKey('doctors.id'),nullable=False)
    date=db.Column(db.Date,nullable=False)
    time=db.Column(db.Time,nullable=False)
    status=db.Column(db.String(20),default='Booked',nullable=False)
    treatment=db.relationship('Treatment',backref='appointment',uselist=False)