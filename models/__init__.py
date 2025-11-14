#Importing SQLAlchemy
from flask_sqlalchemy import SQLAlchemy

#Initialising SQLAlchemy
db = SQLAlchemy()

# Importing all models to register with SQLAlchemy
from .admin import Admin
from .doctor import Doctor
from .patient import Patient
from .appointment import Appointment
from .treatment import Treatment
from .department import Department
from .availability import Availability