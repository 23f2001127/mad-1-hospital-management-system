# controllers/doctor.py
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

doctor_bp = Blueprint("doctor", __name__)

# Helper: get current doctor from session (falls back to query param if provided)
def _get_doctor(doctor_id_param=None):
    did = None
    if doctor_id_param:
        did = int(doctor_id_param)
    else:
        did = session.get("user_id")
    if not did:
        return None
    return Doctor.query.get(did)


# Doctor dashboard
@doctor_bp.route("/doctor_dashboard")
def doctor_dashboard():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified. Log in or provide doctor_id.", "danger")
        return redirect(url_for("web.login"))

    completed = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) == "completed"
    ).count()

    upcoming = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) != "completed"
    ).count()

    return render_template(
        "doctor_dashboard.html",
        doctor=doc,
        completed_count=completed,
        upcoming_count=upcoming
    )


# Past appointments (completed)
@doctor_bp.route("/doctor_dashboard/past")
def doctor_past():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    past_appts = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) == "completed"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    # Attach treatment and patient info for template convenience
    entries = []
    for a in past_appts:
        tr = a.treatment  # relationship (may be None)
        patient = a.patient
        entries.append({
            "appointment": a,
            "treatment": tr,
            "patient": patient
        })

    return render_template("doctor_past.html", doctor=doc, entries=entries)


# Upcoming / Manage appointments
@doctor_bp.route("/doctor_dashboard/upcoming", methods=["GET"])
def doctor_upcoming():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    upcoming_appts = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        func.lower(Appointment.status) != "completed"
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()

    return render_template("doctor_upcoming.html", doctor=doc, appointments=upcoming_appts)


# Update appointment (status / treatment) - form posts to this
@doctor_bp.route("/doctor_dashboard/appointments/<int:appt_id>/update", methods=["POST"])
def update_appointment(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    # Optional: ensure appt.doctor_id == doc.id

    new_status = request.form.get("status")  # expected 'completed'/'cancelled'/'upcoming'
    diagnosis = request.form.get("diagnosis")
    prescription = request.form.get("prescription")
    notes = request.form.get("notes")

    if new_status:
        appt.status = new_status

    # If any treatment info present, insert or update Treatment row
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


# Manage availability - show next 7 days and existing slots
@doctor_bp.route("/doctor_dashboard/availability", methods=["GET"])
def doctor_availability():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    today = date.today()
    days = []
    # Define hours: 10-14 (10..13 -> slot start to start+1) and 17-20 (17..19)
    morning = list(range(10, 14))  # produces [10,11,12,13] => slots 10-11..13-14
    evening = list(range(17, 20))  # [17,18,19] => 17-18..19-20
    hours = morning + evening

    # Query all availability for this doctor in the next 7 days to reduce queries
    date_list = [(today + timedelta(days=i)).isoformat() for i in range(7)]
    existing = Availability.query.filter(
        Availability.doctor_id == doc.id,
        Availability.day.in_(date_list)
    ).all()
    # keyed by (day, start_time_str)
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


# Toggle availability for a date/slot (POST)
@doctor_bp.route("/doctor_dashboard/availability/toggle", methods=["POST"])
def toggle_availability():
    doc = _get_doctor()
    if not doc:
        return {"success": False, "msg": "Not authenticated"}, 403

    date_str = request.form.get("date")  # YYYY-MM-DD
    start_str = request.form.get("start_time")  # HH:MM

    if not date_str or not start_str:
        flash("Invalid slot data", "danger")
        return redirect(url_for("doctor.doctor_availability"))

    # parse time
    try:
        start_time = datetime.strptime(start_str, "%H:%M").time()
    except ValueError:
        flash("Invalid time format", "danger")
        return redirect(url_for("doctor.doctor_availability"))

    # Find existing slot
    existing = Availability.query.filter_by(
        doctor_id=doc.id,
        day=date_str,
        start_time=start_time
    ).first()

    if existing:
        # delete to mark unavailable
        db.session.delete(existing)
        db.session.commit()
        flash(f"Removed availability {date_str} {start_str}", "warning")
    else:
        # create slot entry (end_time = start+1h)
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


# Doctor profile view & update
@doctor_bp.route("/doctor_dashboard/profile", methods=["GET", "POST"])
def doctor_profile():
    doc = _get_doctor(request.args.get("doctor_id"))
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    if request.method == "POST":
        doc.name = request.form.get("name") or doc.name
        doc.age = int(request.form.get("age") or doc.age)
        new_username = request.form.get("username")
        if new_username:
            doc.username = new_username
        new_password = request.form.get("password")
        if new_password:
            doc.password = generate_password_hash(new_password)
        # specialization update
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

    # GET
    dept_name = doc.department.name if getattr(doc, "department", None) else ""
    return render_template("doctor_profile.html", doctor=doc, specialization=dept_name)

# -------------------------
# Add Diagnosis
# -------------------------
@doctor_bp.route("/doctor/add_diagnosis/<int:appt_id>", methods=["GET", "POST"])
def add_diagnosis(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if request.method == "POST":
        diagnosis = request.form.get("diagnosis", "")

        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(
                appointment_id=appt.id,
                diagnosis=diagnosis,
                prescription="",
                notes=""
            )
            db.session.add(treatment)
        else:
            treatment.diagnosis = diagnosis

        db.session.commit()
        flash("Diagnosis added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))

    return render_template("add_diagnosis.html", appointment=appt, doctor=doc)

# -------------------------
# Add Prescription
# -------------------------
@doctor_bp.route("/doctor/add_prescription/<int:appt_id>", methods=["GET", "POST"])
def add_prescription(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if request.method == "POST":
        prescription = request.form.get("prescription", "")

        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(
                appointment_id=appt.id,
                diagnosis="",
                prescription=prescription,
                notes=""
            )
            db.session.add(treatment)
        else:
            treatment.prescription = prescription

        db.session.commit()
        flash("Prescription added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))

    return render_template("add_prescription.html", appointment=appt, doctor=doc)

# -------------------------
# Add Notes
# -------------------------
@doctor_bp.route("/doctor/add_notes/<int:appt_id>", methods=["GET", "POST"])
def add_notes(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if request.method == "POST":
        notes = request.form.get("notes", "")

        treatment = Treatment.query.filter_by(appointment_id=appt.id).first()
        if not treatment:
            treatment = Treatment(
                appointment_id=appt.id,
                diagnosis="",
                prescription="",
                notes=notes
            )
            db.session.add(treatment)
        else:
            treatment.notes = notes

        db.session.commit()
        flash("Notes added successfully!", "success")
        return redirect(url_for("doctor.doctor_upcoming"))

    return render_template("add_notes.html", appointment=appt, doctor=doc)

@doctor_bp.route("/doctor/diagnosis/<int:appt_id>")
def view_diagnosis(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment

    diagnosis = treatment.diagnosis if (treatment and treatment.diagnosis) else "No diagnosis added."

    return render_template("view_diagnosis.html",
                           doctor=doc,
                           appointment=appt,
                           diagnosis=diagnosis)

@doctor_bp.route("/doctor/prescription/<int:appt_id>")
def view_prescription(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment

    prescription = treatment.prescription if (treatment and treatment.prescription) else "No prescription added."

    return render_template("view_prescription.html",
                           doctor=doc,
                           appointment=appt,
                           prescription=prescription)

@doctor_bp.route("/doctor/notes/<int:appt_id>")
def view_notes(appt_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    treatment = appt.treatment

    notes = treatment.notes if (treatment and treatment.notes) else "No notes added."

    return render_template("view_notes.html",
                           doctor=doc,
                           appointment=appt,
                           notes=notes)

@doctor_bp.route("/doctor/patient_history/<int:patient_id>")
def patient_history(patient_id):
    doc = _get_doctor()
    if not doc:
        flash("Doctor not identified.", "danger")
        return redirect(url_for("web.login"))

    patient = Patient.query.get_or_404(patient_id)

    # Only appointments with THIS doctor
    appts = Appointment.query.filter_by(
        doctor_id=doc.id,
        patient_id=patient.id
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()

    return render_template("patient_history.html",
                           doctor=doc,
                           patient=patient,
                           appointments=appts)
