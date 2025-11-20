# Importing Libraries and Database Models
from flask import Blueprint,render_template,redirect,url_for,request,session
from werkzeug.security import generate_password_hash,check_password_hash
from models import db
from models.admin import Admin
from models.doctor import Doctor
from models.patient import Patient
from flask_wtf import FlaskForm
from wtforms import StringField,PasswordField,IntegerField
from wtforms.validators import DataRequired,Length,NumberRange,InputRequired

#Registration Form
class RegistrationForm(FlaskForm):
    name=StringField("Full Name",validators=[DataRequired(),Length(min=2,max=100,message="Name should be between 2 to 100 characters")])
    age=IntegerField("Age",validators=[DataRequired(),NumberRange(min=1,max=120,message="Age must be between 1 and 120")])
    username=StringField("Username",validators=[DataRequired(),Length(min=3,max=50,message="Username must be between 3 and 50 characters")])
    password=PasswordField("Password",validators=[DataRequired(),Length(min=5,max=100,message="Password must be between 5 and 100 characters")])
    contact=IntegerField("Contact Number",validators=[InputRequired(),NumberRange(min=1000000000,max=9999999999,message="Please enter a 10 digit contact number")])
    address=StringField("Address",validators=[DataRequired(),Length(max=200,message="Address should not be longer than 200 characters")])

#Initialising authorisation blueprint
auth=Blueprint("auth", __name__)

#Patient Registration
@auth.route("/register",methods=["GET","POST"])
def register():
    form=RegistrationForm()
    if form.validate_on_submit():
        existing=Patient.query.filter_by(username=form.username.data).first()
        if existing:
            return render_template("register.html",
                                   form=form,
                                   error="Username already exists")
        hashed_password=generate_password_hash(form.password.data)
        patient=Patient(name=form.name.data,
                        age=form.age.data,
                        username=form.username.data,
                        password=hashed_password,
                        contact=form.contact.data,
                        address=form.address.data)
        db.session.add(patient)
        db.session.commit()
        return redirect(url_for("auth.login"))
    return render_template("register.html",form=form)

#User Login
@auth.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form["username"]
        password=request.form["password"]

        admin=Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password,password):
            session["role"]="admin"
            session["user_id"]=admin.id
            return redirect(url_for("web.admin_dashboard"))

        doctor=Doctor.query.filter_by(username=username).first()
        if doctor and check_password_hash(doctor.password,password):
            session["role"]="doctor"
            session["user_id"]=doctor.id
            return redirect(url_for("doctor.doctor_dashboard"))

        patient=Patient.query.filter_by(username=username).first()
        if patient and check_password_hash(patient.password,password):
            session["role"]="patient"
            session["user_id"]=patient.id
            return redirect(url_for("patient.patient_dashboard"))

        return render_template("login.html",error="Invalid username or password")
    return render_template("login.html")

#User Logout
@auth.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))