# Controller for patient functionalities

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
from sqlalchemy import func
from werkzeug.security import generate_password_hash

# Defining pateint blueprint
patient_bp = Blueprint("patient", __name__)

# Mandating login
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


# Get current patient
def _get_patient(patient_id_param=None):
    pid = None
    if patient_id_param:
        try:
            pid = int(patient_id_param)
        except:
            pid = None
    else:
        pid = session.get("user_id")

    if not pid:
        return None

    return Patient.query.get(pid)

# Patient Dashboard
@patient_bp.route("/patient_dashboard")
@login_required(role="patient")
def patient_dashboard():
    pat = _get_patient(request.args.get("patient_id"))
    if not pat:
        flash("Patient not identified.", "danger")
        return redirect(url_for("auth.login"))

    completed = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) == "completed"
    ).count()

    upcoming = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) != "completed",
        func.lower(Appointment.status) != "cancelled"
    ).count()

    return render_template(
        "patient_dashboard.html",
        patient=pat,
        completed_count=completed,
        upcoming_count=upcoming
    )

# Patient Profile
@patient_bp.route("/patient/profile", methods=["GET", "POST"])
@login_required(role="patient")
def patient_profile():
    pat = _get_patient(request.args.get("patient_id"))
    if not pat:
        flash("Patient not identified.", "danger")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        pat.name = request.form.get("name") or pat.name

        age = request.form.get("age")
        if age:
            try:
                pat.age = int(age)
            except:
                pass

        username = request.form.get("username")
        if username:
            pat.username = username

        contact = request.form.get("contact")
        if contact:
            pat.contact = contact

        address = request.form.get("address")
        if address:
            pat.address = address

        password = request.form.get("password")
        if password:
            pat.password = generate_password_hash(password)

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("patient.patient_profile"))

    return render_template("patient_profile.html", patient=pat)

# Patient Appointments 
@patient_bp.route("/patient/appointments")
@login_required(role="patient")
def patient_appointments():
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))

    past = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) == "completed"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    past_entries = []
    for a in past:
        past_entries.append({
            "appointment": a,
            "doctor": a.doctor,
            "treatment": a.treatment
        })

    upcoming = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) != "completed",
        func.lower(Appointment.status) != "cancelled"
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()

    upcoming_entries = []
    for a in upcoming:
        upcoming_entries.append({
            "appointment": a,
            "doctor": a.doctor
        })

    cancelled = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) == "cancelled"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    cancelled_entries = []
    for a in cancelled:
        cancelled_entries.append({
            "appointment": a,
            "doctor": a.doctor
        })

    return render_template(
        "patient_appointments.html",
        patient=pat,
        past_entries=past_entries,
        upcoming_entries=upcoming_entries,
        cancelled_entries=cancelled_entries
    )

# Cancel Appointment
@patient_bp.route("/patient/cancel/<int:appt_id>", methods=["POST"])
@login_required(role="patient")
def cancel_appointment(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if appt.patient_id != pat.id:
        flash("Not allowed.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    appt.status = "cancelled"
    db.session.commit()

    flash("Appointment cancelled.", "warning")
    return redirect(url_for("patient.patient_appointments"))

# View Treatment Detail
@patient_bp.route("/patient/appointment/<int:appt_id>/<string:kind>")
@login_required(role="patient")
def appointment_detail(appt_id, kind):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))

    appt = Appointment.query.get_or_404(appt_id)
    if appt.patient_id != pat.id:
        flash("Not allowed.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    tr = appt.treatment
    content = ""

    if tr:
        if kind == "diagnosis":
            content = tr.diagnosis or ""
        elif kind == "prescription":
            content = tr.prescription or ""
        elif kind == "notes":
            content = tr.notes or ""

    title_map = {
        "diagnosis": "Diagnosis",
        "prescription": "Prescription",
        "notes": "Notes"
    }

    return render_template(
        "patient_treatment_detail.html",
        patient=pat,
        appointment=appt,
        detail_type=title_map.get(kind, "Detail"),
        content=content
    )

# List Doctors (search)
@patient_bp.route("/patient/doctors")
@login_required(role="patient")
def patient_doctors():
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))

    name_q = request.args.get("name", "").strip()
    spec_q = request.args.get("specialisation", "").strip()

    query = Doctor.query.filter(getattr(Doctor, "is_blacklisted", False) == False)
    query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)

    if name_q:
        query = query.filter(Doctor.name.ilike(f"%{name_q}%"))

    if spec_q:
        query = query.filter(Department.name.ilike(f"%{spec_q}%"))

    query = query.order_by(Department.name.asc().nullsfirst(), Doctor.name.asc())
    doctors = query.all()

    return render_template("patient_doctors.html", patient=pat, doctors=doctors)

# Schedule: Choose doctor
@patient_bp.route("/patient/schedule")
@login_required(role="patient")
def patient_schedule():
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))

    name_q = request.args.get("name", "").strip()
    spec_q = request.args.get("specialisation", "").strip()

    query = (
        db.session.query(Doctor)
        .join(Department, Doctor.specialization_id == Department.id, isouter=True)
        .filter(getattr(Doctor, "is_blacklisted", False) == False)
    )

    if name_q:
        query = query.filter(Doctor.name.ilike(f"%{name_q}%"))

    if spec_q:
        query = query.filter(Department.name.ilike(f"%{spec_q}%"))

    query = query.order_by(Department.name.asc().nullsfirst(), Doctor.name.asc())
    doctors = query.all()

    return render_template("patient_schedule.html", patient=pat, doctors=doctors)

# Slot grid
def _build_slot_grid_for_doctor(doc_id, current_patient_id=None, current_appt=None):
    today = date.today()
    days = []

    morning = list(range(10, 14))
    evening = list(range(17, 20))
    hours = morning + evening

    date_objs = [today + timedelta(days=i) for i in range(7)]
    date_strs = [d.isoformat() for d in date_objs]

    avail = Availability.query.filter(
        Availability.doctor_id == doc_id,
        Availability.day.in_(date_strs)
    ).all()

    avail_set = set((a.day, a.start_time.strftime("%H:%M")) for a in avail)

    appts = Appointment.query.filter(
        Appointment.doctor_id == doc_id,
        Appointment.date.in_(date_objs),
        func.lower(Appointment.status) != "cancelled"
    ).all()

    appt_map = {}
    for a in appts:
        appt_map[(a.date.isoformat(), a.time.strftime("%H:%M"))] = a

    for d, d_str in zip(date_objs, date_strs):
        slots = []
        for h in hours:
            start = time(hour=h)
            end = (datetime.combine(date.min, start) + timedelta(hours=1)).time()

            start_str = start.strftime("%H:%M")
            key = (d_str, start_str)

            state = "unavailable"
            appt_id_val = None

            if key not in avail_set:
                state = "unavailable"
            else:
                appt = appt_map.get(key)
                if appt:
                    if current_patient_id and appt.patient_id == current_patient_id:
                        state = "booked"
                        appt_id_val = appt.id
                    else:
                        state = "engaged"
                else:
                    state = "available"

            if current_appt and current_appt.date == d and current_appt.time.strftime("%H:%M") == start_str:
                state = "booked"
                appt_id_val = current_appt.id

            slots.append({
                "start_time": start_str,
                "end_time": end.strftime("%H:%M"),
                "state": state,
                "appt_id": appt_id_val
            })

        days.append({
            "date": d,
            "date_str": d_str,
            "weekday": d.strftime("%a"),
            "slots": slots
        })

    return days

@patient_bp.route("/patient/schedule/<int:doctor_id>")
@login_required(role="patient")
def patient_schedule_doctor(doctor_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))
    doc = Doctor.query.get_or_404(doctor_id)
    days = _build_slot_grid_for_doctor(doc.id, current_patient_id=pat.id)
    return render_template("patient_schedule_doctor.html", patient=pat, doctor=doc, days=days)


@patient_bp.route("/patient/book/<int:doctor_id>", methods=["POST"])
@login_required(role="patient")
def patient_book(doctor_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))
    doc = Doctor.query.get_or_404(doctor_id)

    date_str = request.form.get("date")
    time_str = request.form.get("start_time")

    if not date_str or not time_str:
        flash("Invalid slot.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doctor_id))

    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        t = datetime.strptime(time_str, "%H:%M").time()
    except:
        flash("Invalid date/time format.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doctor_id))

    avail = Availability.query.filter_by(
        doctor_id=doctor_id,
        day=date_str,
        start_time=t
    ).first()

    if not avail:
        flash("Doctor unavailable.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doctor_id))

    existing = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == d,
        Appointment.time == t,
        func.lower(Appointment.status) != "cancelled"
    ).first()

    if existing:
        if existing.patient_id == pat.id:
            flash("You already booked this slot.", "info")
        else:
            flash("Slot already booked.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doctor_id))

    new_appt = Appointment(
        patient_id=pat.id,
        doctor_id=doctor_id,
        date=d,
        time=t,
        status="Booked"
    )
    db.session.add(new_appt)
    db.session.commit()

    flash("Appointment booked!", "success")
    return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doctor_id))


@patient_bp.route("/patient/reschedule/<int:appt_id>")
@login_required(role="patient")
def reschedule(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    if appt.patient_id != pat.id:
        flash("Not allowed.", "danger")
        return redirect(url_for("patient.patient_appointments"))
    doc = appt.doctor
    days = _build_slot_grid_for_doctor(doc.id, current_patient_id=pat.id, current_appt=appt)
    return render_template("patient_reschedule.html", patient=pat, appointment=appt, doctor=doc, days=days)


@patient_bp.route("/patient/reschedule/<int:appt_id>/commit", methods=["POST"])
@login_required(role="patient")
def reschedule_commit(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in.", "danger")
        return redirect(url_for("auth.login"))
    appt = Appointment.query.get_or_404(appt_id)
    if appt.patient_id != pat.id:
        flash("Not allowed.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    date_str = request.form.get("date")
    time_str = request.form.get("start_time")

    if not (date_str and time_str):
        flash("Invalid slot.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        t = datetime.strptime(time_str, "%H:%M").time()
    except:
        flash("Invalid format.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    if appt.date == d and appt.time == t:
        flash("Slot unchanged.", "info")
        return redirect(url_for("patient.patient_appointments"))

    avail = Availability.query.filter_by(
        doctor_id=appt.doctor_id,
        day=date_str,
        start_time=t
    ).first()

    if not avail:
        flash("Doctor unavailable.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    conflict = Appointment.query.filter(
        Appointment.doctor_id == appt.doctor_id,
        Appointment.date == d,
        Appointment.time == t,
        func.lower(Appointment.status) != "cancelled",
        Appointment.id != appt.id
    ).first()

    if conflict:
        flash("Slot already booked.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    appt.date = d
    appt.time = t
    if appt.status.lower() == "completed":
        appt.status = "Booked"

    db.session.commit()
    flash("Appointment rescheduled!", "success")
    return redirect(url_for("patient.patient_appointments"))