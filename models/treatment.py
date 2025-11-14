#Treatments Database
from . import db
from datetime import datetime
class Treatment(db.Model):
    __tablename__='treatments'
    id=db.Column(db.Integer,primary_key=True)
    appointment_id=db.Column(db.Integer,db.ForeignKey('appointments.id'),unique=True,nullable=False)
    diagnosis=db.Column(db.String(200))
    prescription=db.Column(db.String(200))
    notes=db.Column(db.String(300))
    created_at=db.Column(db.DateTime,default=datetime.utcnow)