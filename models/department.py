#Department Database
from . import db
class Department(db.Model):
    __tablename__='departments'
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(100),nullable=False,unique=True)
    description=db.Column(db.String(200))
    doctors=db.relationship('Doctor',backref='department',lazy=True)