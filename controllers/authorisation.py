# Controller for registration and login

# Importing Libraries and Database Models
from flask import Blueprint, render_template, redirect, url_for, request, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from models import db
from models.admin import Admin
from models.doctor import Doctor
from models.patient import Patient
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, IntegerField
from wtforms.validators import DataRequired, Length, NumberRange, InputRequired

# Registration Form
class RegistrationForm(FlaskForm):
    name = StringField("Full Name", validators=[
        DataRequired(),
        Length(min=2, max=100, message="Name should be between 2 to 100 characters")
    ])
    age = IntegerField("Age", validators=[
        DataRequired(),
        NumberRange(min=1, max=120, message="Age must be between 1 and 120")
    ])
    username = StringField("Username", validators=[
        DataRequired(),
        Length(min=3, max=50, message="Username must be between 3 and 50 characters")
    ])
    password = PasswordField("Password", validators=[
        DataRequired(),
        Length(min=5, max=100, message="Password must be between 5 and 100 characters")
    ])
    contact = IntegerField("Contact Number", validators=[
        InputRequired(),
        NumberRange(min=1000000000, max=9999999999, message="Please enter a 10 digit contact number")
    ])
    address = StringField("Address", validators=[
        DataRequired(),
        Length(max=200, message="Address should not be longer than 200 characters")
    ])

# Initialising authorisation blueprint
auth = Blueprint("auth", __name__)

# Patient Registration
@auth.route("/register", methods=["GET", "POST"])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        existing = Patient.query.filter_by(username=form.username.data).first()
        if existing:
            return render_template("register.html", form=form, error="Username already exists")

        hashed_password = generate_password_hash(form.password.data)
        patient = Patient(
            name=form.name.data,
            age=form.age.data,
            username=form.username.data,
            password=hashed_password,
            contact=form.contact.data,
            address=form.address.data
        )
        db.session.add(patient)
        db.session.commit()
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form=form)


# Role Based User Login
@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        # Admin 
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password, password):
            session["role"] = "admin"
            session["user_id"] = admin.id
            flash("Logged in as admin.", "success")
            return redirect(url_for("web.admin_dashboard"))

        # Doctor
        doctor = Doctor.query.filter_by(username=username).first()
        if doctor:
            if getattr(doctor, "is_blacklisted", False):
                return render_template(
                    "login.html",
                    error="Your account access has been revoked. Please contact admin for more details."
                )
            if check_password_hash(doctor.password, password):
                session["role"] = "doctor"
                session["user_id"] = doctor.id
                flash("Logged in as doctor.", "success")
                return redirect(url_for("doctor.doctor_dashboard"))

        # Patient
        patient = Patient.query.filter_by(username=username).first()
        if patient:
            if getattr(patient, "is_blacklisted", False):
                return render_template(
                    "login.html",
                    error="Your account access has been revoked. Please contact admin for more details."
                )
            if check_password_hash(patient.password, password):
                session["role"] = "patient"
                session["user_id"] = patient.id
                flash("Logged in as patient.", "success")
                return redirect(url_for("patient.patient_dashboard"))

        return render_template("login.html", error="Invalid username or password")
    return render_template("login.html")


# Logout
@auth.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("auth.login"))