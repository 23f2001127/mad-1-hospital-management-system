#Controller for doctor functionalities

#Importing all libraries
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db
from models.doctor import Doctor
from models.patient import Patient
from models.appointment import Appointment
from models.treatment import Treatment
from models.availability import Availability
from models.department import Department
from datetime import datetime, date, timedelta, time
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

#Definiing Blueprint for doctor functionalities
doctor_bp = Blueprint("doctor", __name__)

# Mandating Login to prevent URL based access
def login_required(role=None):
    def decorator(f):
        def wrapped(*args, **kwargs):
            user_role = session.get("role")
            user_id = session.get("user_id")

            if not user_role or not user_id:
                flash("Please log in to access that page.", "danger")
                return redirect(url_for("auth.login"))

            if role and user_role != role:
                flash("You do not have permission to access that page.", "danger")
                return redirect(url_for("auth.login"))

            return f(*args, **kwargs)

        wrapped.__name__ = f.__name__  
        return wrapped
    return decorator

# Get current doctor from session
def _get_doctor(doctor_id_param=None):
    did = None
    if doctor_id_param:
        try:
            did = int(doctor_id_param)
        except:
            did = None
    else:
        did = session.get("user_id")
    if not did:
        return None
    return Doctor.query.get(did)

# Doctor dashboard
@doctor_bp.route("/doctor_dashboard")
@login_required(role="doctor")
def doctor_dashboard():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified. Log in or provide doctor_id.", "danger")
        return redirect(url_for("auth.login"))

    completed = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) == "completed"
    ).count()

    upcoming = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) != "completed",
        func.lower(Appointment.status) != "cancelled"
    ).count()

    return render_template(
        "doctor_dashboard.html",
        doctor=doc,
        completed_count=completed,
        upcoming_count=upcoming
    )


# Past appointments 
@doctor_bp.route("/doctor_dashboard/past")
@login_required(role="doctor")
def doctor_past():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))

    past_appts = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) == "completed"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    entries = []
    for a in past_appts:
        tr = a.treatment
        patient = a.patient
        entries.append({
            "appointment": a,
            "treatment": tr,
            "patient": patient
        })

    return render_template("doctor_past.html", doctor=doc, entries=entries)


# Upcoming appointments
@doctor_bp.route("/doctor_dashboard/upcoming", methods=["GET"])
@login_required(role="doctor")
def doctor_upcoming():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))

    upcoming_appts = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) != "completed",
        func.lower(Appointment.status) != "cancelled"
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()

    cancelled_appts = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) == "cancelled"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    return render_template("doctor_upcoming.html",
                           doctor=doc,
                           appointments=upcoming_appts,
                           cancelled_appointments=cancelled_appts)

# Update appointment status
@doctor_bp.route("/doctor_dashboard/appointments/<int:appt_id>/update", methods=["POST"])
@login_required(role="doctor")
def update_appointment(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))

    appt = Appointment.query.get_or_404(appt_id)

    new_status = request.form.get("status")
    diagnosis = request.form.get("diagnosis")
    prescription = request.form.get("prescription")
    notes = request.form.get("notes")

    if new_status:
        appt.status = new_status

    if any([diagnosis, prescription, notes]):
        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(appointment_id=appt.id,
                                  diagnosis=diagnosis or "",
                                  prescription=prescription or "",
                                  notes=notes or "")
            db.session.add(treatment)
        else:
            treatment.diagnosis = diagnosis or treatment.diagnosis
            treatment.prescription = prescription or treatment.prescription
            treatment.notes = notes or treatment.notes

    db.session.commit()
    flash("Appointment updated.", "success")
    return redirect(url_for("doctor.doctor_upcoming"))


# Manage availability
@doctor_bp.route("/doctor_dashboard/availability", methods=["GET"])
@login_required(role="doctor")
def doctor_availability():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))

    today = date.today()
    days = []
    morning = list(range(10, 14))
    evening = list(range(17, 20))
    hours = morning + evening

    date_list = [(today + timedelta(days=i)).isoformat() for i in range(7)]
    existing = Availability.query.filter(
        Availability.doctor_id == doc.id,
        Availability.day.in_(date_list)
    ).all()

    existing_set = set()
    for e in existing:
        st = e.start_time.strftime("%H:%M")
        existing_set.add((e.day, st))

    for i in range(7):
        d = today + timedelta(days=i)
        slots = []
        for h in hours:
            start_dt = time(hour=h, minute=0)
            end_dt = (datetime.combine(date.min, start_dt) + timedelta(hours=1)).time()
            start_str = start_dt.strftime("%H:%M")
            end_str = end_dt.strftime("%H:%M")
            is_available = (d.isoformat(), start_str) in existing_set
            slots.append({
                "start_time": start_str,
                "end_time": end_str,
                "available": is_available
            })
        days.append({
            "date": d,
            "date_str": d.strftime("%Y-%m-%d"),
            "weekday": d.strftime("%a"),
            "slots": slots
        })

    return render_template("doctor_availability.html", doctor=doc, days=days)


# Toggle availability for slots
@doctor_bp.route("/doctor_dashboard/availability/toggle", methods=["POST"])
@login_required(role="doctor")
def toggle_availability():
    doc = _get_doctor()
    if not doc:
        return {"success": False, "msg": "Not authenticated"}, 403

    date_str = request.form.get("date")
    start_str = request.form.get("start_time")

    if not date_str or not start_str:
        flash("Invalid slot data", "danger")
        return redirect(url_for("doctor.doctor_availability"))

    try:
        start_time = datetime.strptime(start_str, "%H:%M").time()
    except ValueError:
        flash("Invalid time format", "danger")
        return redirect(url_for("doctor.doctor_availability"))

    existing = Availability.query.filter_by(
        doctor_id=doc.id,
        day=date_str,
        start_time=start_time
    ).first()

    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash(f"Removed availability {date_str} {start_str}", "warning")
    else:
        end_time = (datetime.combine(date.min, start_time) + timedelta(hours=1)).time()
        new_slot = Availability(
            doctor_id=doc.id,
            day=date_str,
            start_time=start_time,
            end_time=end_time
        )
        db.session.add(new_slot)
        db.session.commit()
        flash(f"Added availability {date_str} {start_str}", "success")

    return redirect(url_for("doctor.doctor_availability"))


# View & update doctor profile 
@doctor_bp.route("/doctor_dashboard/profile", methods=["GET", "POST"])
@login_required(role="doctor")
def doctor_profile():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        doc.name = request.form.get("name") or doc.name
        doc.age = int(request.form.get("age") or doc.age)
        new_username = request.form.get("username")
        if new_username:
            doc.username = new_username
        new_password = request.form.get("password")
        if new_password:
            doc.password = generate_password_hash(new_password)
        spec = request.form.get("specialisation")
        if spec:
            dep = Department.query.filter(func.lower(Department.name) == spec.lower()).first()
            if not dep:
                dep = Department(name=spec)
                db.session.add(dep)
                db.session.commit()
            doc.specialization_id = dep.id

        db.session.commit()
        flash("Profile updated", "success")
        return redirect(url_for("doctor.doctor_profile"))

    dept_name = doc.department.name if getattr(doc, "department", None) else ""
    return render_template("doctor_profile.html", doctor=doc, specialization=dept_name)


# Add and view diagnosis, prescription, notes
@doctor_bp.route("/doctor/add_diagnosis/<int:appt_id>", methods=["GET", "POST"])
@login_required(role="doctor")
def add_diagnosis(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    if request.method == "POST":
        diagnosis = request.form.get("diagnosis", "")
        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(appointment_id=appt.id, diagnosis=diagnosis, prescription="", notes="")
            db.session.add(treatment)
        else:
            treatment.diagnosis = diagnosis
        db.session.commit()
        flash("Diagnosis added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))
    return render_template("add_diagnosis.html", appointment=appt, doctor=doc)


@doctor_bp.route("/doctor/add_prescription/<int:appt_id>", methods=["GET", "POST"])
@login_required(role="doctor")
def add_prescription(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    if request.method == "POST":
        prescription = request.form.get("prescription", "")
        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(appointment_id=appt.id, diagnosis="", prescription=prescription, notes="")
            db.session.add(treatment)
        else:
            treatment.prescription = prescription
        db.session.commit()
        flash("Prescription added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))
    return render_template("add_prescription.html", appointment=appt, doctor=doc)


@doctor_bp.route("/doctor/add_notes/<int:appt_id>", methods=["GET", "POST"])
@login_required(role="doctor")
def add_notes(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    if request.method == "POST":
        notes = request.form.get("notes", "")
        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(appointment_id=appt.id, diagnosis="", prescription="", notes=notes)
            db.session.add(treatment)
        else:
            treatment.notes = notes
        db.session.commit()
        flash("Notes added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))
    return render_template("add_notes.html", appointment=appt, doctor=doc)


@doctor_bp.route("/doctor/diagnosis/<int:appt_id>")
@login_required(role="doctor")
def view_diagnosis(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment
    diagnosis = treatment.diagnosis if (treatment and treatment.diagnosis) else "No diagnosis added."
    return render_template("view_diagnosis.html", doctor=doc, appointment=appt, diagnosis=diagnosis)


@doctor_bp.route("/doctor/prescription/<int:appt_id>")
@login_required(role="doctor")
def view_prescription(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment
    prescription = treatment.prescription if (treatment and treatment.prescription) else "No prescription added."
    return render_template("view_prescription.html", doctor=doc, appointment=appt, prescription=prescription)


@doctor_bp.route("/doctor/notes/<int:appt_id>")
@login_required(role="doctor")
def view_notes(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment
    notes = treatment.notes if (treatment and treatment.notes) else "No notes added."
    return render_template("view_notes.html", doctor=doc, appointment=appt, notes=notes)


@doctor_bp.route("/doctor/patient_history/<int:patient_id>")
@login_required(role="doctor")
def patient_history(patient_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("auth.login"))
    patient = Patient.query.get_or_404(patient_id)
    appts = Appointment.query.filter_by(
        doctor_id=doc.id,
        patient_id=patient.id
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()
    return render_template("patient_history.html", doctor=doc, patient=patient, appointments=appts)