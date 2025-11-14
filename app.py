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

#Initialising Flask App
app=Flask(__name__)

# Configuring database
app.config["SQLALCHEMY_DATABASE_URI"]="sqlite:///darwin.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"]=False

# Initialising database with app
db.init_app(app)

#Homepage
@app.route("/")
def home():
    return render_template("index.html")

#Running the flask app in debugging mode
if __name__=="__main__":
    app.run(debug=True)