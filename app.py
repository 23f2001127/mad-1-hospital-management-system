#Hospital Management System App

#Importing Libraries And Files
from flask import Flask, render_template
from models import db
from models.admin import Admin
from models.doctor import Doctor
from models.patient import Patient
from models.department import Department
from models.appointment import Appointment
from models.treatment import Treatment
from models.availability import Availability
from controllers.authorisation import auth
from controllers.web import web
from controllers.doctor import doctor_bp
from controllers.patient import patient_bp
from controllers.authorisation import auth

#Initialising Flask Application
app=Flask(__name__)

# Configuring database
app.config["SQLALCHEMY_DATABASE_URI"]="sqlite:///darwin.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"]=False
app.config["SECRET_KEY"]="ABC"

# Initialising database with app
db.init_app(app)

#Registering blueprints for authorisation, admin, doctor and patient
app.register_blueprint(auth)
app.register_blueprint(web)
app.register_blueprint(doctor_bp)
app.register_blueprint(patient_bp)

#Running the flask app in debugging mode
if __name__=="__main__":
    app.run(debug=True)