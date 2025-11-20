# controllers/patient.py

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

patient_bp = Blueprint("patient", __name__)

# -------------------------
# Helper: current patient
# -------------------------
def _get_patient(patient_id_param=None):
    pid = None
    if patient_id_param:
        try:
            pid = int(patient_id_param)
        except ValueError:
            pid = None
    else:
        pid = session.get("user_id")
    if not pid:
        return None
    return Patient.query.get(pid)


# -------------------------
# Patient Dashboard
# -------------------------
@patient_bp.route("/patient_dashboard")
def patient_dashboard():
    pat = _get_patient(request.args.get("patient_id"))
    if not pat:
        flash("Patient not identified. Please log in.", "danger")
        return redirect(url_for("web.login"))

    # Completed = status == 'completed'
    completed_count = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) == "completed"
    ).count()

    # Upcoming = everything not completed (could include 'booked', 'upcoming', 'cancelled')
    upcoming_count = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) != "completed"
    ).count()

    return render_template(
        "patient_dashboard.html",
        patient=pat,
        patient_name=pat.name,
        completed_count=completed_count,
        upcoming_count=upcoming_count
    )


# -------------------------
# Update profile
# -------------------------
@patient_bp.route("/patient/profile", methods=["GET", "POST"])
def patient_profile():
    pat = _get_patient(request.args.get("patient_id"))
    if not pat:
        flash("Patient not identified. Please log in.", "danger")
        return redirect(url_for("web.login"))

    if request.method == "POST":
        pat.name = request.form.get("name") or pat.name
        age_val = request.form.get("age")
        if age_val:
            try:
                pat.age = int(age_val)
            except ValueError:
                pass

        new_username = request.form.get("username")
        if new_username:
            pat.username = new_username

        new_contact = request.form.get("contact")
        if new_contact:
            try:
                pat.contact = int(new_contact)
            except ValueError:
                pass

        new_address = request.form.get("address")
        if new_address:
            pat.address = new_address

        new_password = request.form.get("password")
        if new_password:
            pat.password = generate_password_hash(new_password)

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("patient.patient_profile"))

    # GET
    return render_template("patient_profile.html", patient=pat)


# -------------------------
# View all appointments (past + upcoming)
# -------------------------
@patient_bp.route("/patient/appointments")
def patient_appointments():
    pat = _get_patient(request.args.get("patient_id"))
    if not pat:
        flash("Patient not identified. Please log in.", "danger")
        return redirect(url_for("web.login"))

    # past = completed
    past_appts = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) == "completed"
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    past_entries = []
    for a in past_appts:
        doc = a.doctor
        tr = a.treatment
        past_entries.append({
            "appointment": a,
            "doctor": doc,
            "treatment": tr
        })

    # upcoming = not completed (may include cancelled + booked)
    upcoming_appts = Appointment.query.filter(
        Appointment.patient_id == pat.id,
        func.lower(Appointment.status) != "completed"
    ).order_by(Appointment.date.asc(), Appointment.time.asc()).all()

    upcoming_entries = []
    for a in upcoming_appts:
        doc = a.doctor
        upcoming_entries.append({
            "appointment": a,
            "doctor": doc
        })

    return render_template(
        "patient_appointments.html",
        patient=pat,
        past_entries=past_entries,
        upcoming_entries=upcoming_entries
    )


# -------------------------
# Cancel appointment
# -------------------------
@patient_bp.route("/patient/cancel/<int:appt_id>", methods=["POST"])
def cancel_appointment(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    if appt.patient_id != pat.id:
        flash("You cannot cancel another patient's appointment.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    appt.status = "cancelled"
    db.session.commit()
    flash("Appointment cancelled.", "warning")
    return redirect(url_for("patient.patient_appointments"))


# -------------------------
# View treatment details (diagnosis / prescription / notes)
# -------------------------
@patient_bp.route("/patient/appointment/<int:appt_id>/<string:kind>")
def appointment_detail(appt_id, kind):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)
    if appt.patient_id != pat.id:
        flash("You cannot view another patient's details.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    tr = appt.treatment
    kind = kind.lower()
    if not tr:
        content = ""
    elif kind == "diagnosis":
        content = tr.diagnosis or ""
    elif kind == "prescription":
        content = tr.prescription or ""
    elif kind == "notes":
        content = tr.notes or ""
    else:
        flash("Unknown detail type.", "danger")
        return redirect(url_for("patient.patient_appointments"))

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



# -------------------------
# View doctors (search)
# -------------------------
@patient_bp.route("/patient/doctors")
def patient_doctors():
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    name_q = request.args.get("name", "").strip()
    spec_q = request.args.get("specialisation", "").strip()

    query = Doctor.query.filter(Doctor.is_blacklisted == False)

    if name_q:
        query = query.filter(Doctor.name.ilike(f"%{name_q}%"))

    if spec_q:
        # join with department for specialization name
        query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)\
                     .filter(Department.name.ilike(f"%{spec_q}%"))

    # sort by specialisation name then doctor name
    query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)\
                 .order_by(Department.name.asc().nullsfirst(), Doctor.name.asc())

    doctors = query.all()

    return render_template(
        "patient_doctors.html",
        patient=pat,
        doctors=doctors
    )


# -------------------------
# Schedule: choose doctor
# -------------------------
@patient_bp.route("/patient/schedule")
def patient_schedule():
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    name_q = request.args.get("name", "").strip()
    spec_q = request.args.get("specialisation", "").strip()

    query = Doctor.query.filter(Doctor.is_blacklisted == False)

    if name_q:
        query = query.filter(Doctor.name.ilike(f"%{name_q}%"))

    if spec_q:
        query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)\
                     .filter(Department.name.ilike(f"%{spec_q}%"))

    query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)\
                 .order_by(Department.name.asc().nullsfirst(), Doctor.name.asc())

    doctors = query.all()

    return render_template(
        "patient_schedule.html",
        patient=pat,
        doctors=doctors
    )


# -------------------------
# Helper to build 7-day slot grid for a doctor
# -------------------------
def _build_slot_grid_for_doctor(doc_id, current_patient_id=None, current_appt=None):
    """
    Returns 'days' list:
    each day: {
      'date': date_obj,
      'date_str': 'YYYY-MM-DD',
      'weekday': 'Mon',
      'slots': [
          { 'start_time': '10:00',
            'end_time': '11:00',
            'state': 'available' | 'unavailable' | 'engaged' | 'booked'
          }, ...
      ]
    }
    """
    today = date.today()
    days = []

    # hours list (start times)
    morning = list(range(10, 14))  # 10,11,12,13
    evening = list(range(17, 20))  # 17,18,19
    hours = morning + evening

    # date strings & objs
    date_objs = [today + timedelta(days=i) for i in range(7)]
    date_strs = [d.isoformat() for d in date_objs]

    # Availability for this doctor
    avail_rows = Availability.query.filter(
        Availability.doctor_id == doc_id,
        Availability.day.in_(date_strs)
    ).all()

    avail_set = set(
        (a.day, a.start_time.strftime("%H:%M"))
        for a in avail_rows
    )

    # Appointments for this doctor in these 7 days (ignore cancelled)
    appts = Appointment.query.filter(
        Appointment.doctor_id == doc_id,
        Appointment.date.in_(date_objs),
        func.lower(Appointment.status) != "cancelled"
    ).all()

    appt_map = {}
    for a in appts:
        key = (a.date.isoformat(), a.time.strftime("%H:%M"))
        appt_map[key] = a

    for d, d_str in zip(date_objs, date_strs):
        slots = []
        for h in hours:
            start_dt = time(hour=h, minute=0)
            end_dt = (datetime.combine(date.min, start_dt) + timedelta(hours=1)).time()
            start_str = start_dt.strftime("%H:%M")
            end_str = end_dt.strftime("%H:%M")

            key = (d_str, start_str)
            
            state = "unavailable"
            appt_id_value = None
            
            if key not in avail_set:
                state = "unavailable"
            else:
                appt = appt_map.get(key)
                if appt:
                    if current_patient_id and appt.patient_id == current_patient_id:
                        # if this is the same appt as current_appt, it's 'booked' (blue)
                        state = "booked"
                        appt_id_value = appt.id 
                    else:
                        # some other patient already took this slot
                        state = "engaged"
                        
                else:
                    state = "available"
                    

            # If we are rescheduling and this slot is exactly the current appointment's slot,
            # keep it as 'booked' even if logic above says 'engaged'
            if current_appt is not None:
                if (current_appt.date == d) and (current_appt.time.strftime("%H:%M") == start_str):
                    state = "booked"
                    appt_id_value = current_appt.id

            slots.append({
                "start_time": start_str,
                "end_time": end_str,
                "state": state,
                "appt_id": appt_id_value
            })

        days.append({
            "date": d,
            "date_str": d_str,
            "weekday": d.strftime("%a"),
            "slots": slots
        })

    return days


# -------------------------
# Schedule with a specific doctor (show grid)
# -------------------------
@patient_bp.route("/patient/schedule/<int:doctor_id>")
def patient_schedule_doctor(doctor_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    doc = Doctor.query.get_or_404(doctor_id)

    days = _build_slot_grid_for_doctor(doc.id, current_patient_id=pat.id)

    return render_template(
        "patient_schedule_doctor.html",
        patient=pat,
        doctor=doc,
        days=days
    )


# -------------------------
# Book slot (from schedule)
# -------------------------
@patient_bp.route("/patient/book/<int:doctor_id>", methods=["POST"])
def patient_book(doctor_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    doc = Doctor.query.get_or_404(doctor_id)

    date_str = request.form.get("date")
    time_str = request.form.get("start_time")

    if not date_str or not time_str:
        flash("Invalid slot selected.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doc.id))

    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        t = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        flash("Invalid date/time format.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doc.id))

    # Check doctor availability
    avail = Availability.query.filter_by(
        doctor_id=doc.id,
        day=date_str,
        start_time=t
    ).first()
    if not avail:
        flash("Doctor is not available in that slot.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doc.id))

    # Check if slot already booked by someone else (non-cancelled)
    existing = Appointment.query.filter(
        Appointment.doctor_id == doc.id,
        Appointment.date == d,
        Appointment.time == t,
        func.lower(Appointment.status) != "cancelled"
    ).first()

    if existing:
        if existing.patient_id == pat.id:
            flash("You already have this appointment.", "info")
        else:
            flash("Slot already booked by another patient.", "danger")
        return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doc.id))

    # All good: create appointment
    new_appt = Appointment(
        patient_id=pat.id,
        doctor_id=doc.id,
        date=d,
        time=t,
        status="Booked"
    )
    db.session.add(new_appt)
    db.session.commit()
    flash("Appointment booked successfully!", "success")
    return redirect(url_for("patient.patient_schedule_doctor", doctor_id=doc.id))


# -------------------------
# Reschedule: display grid
# -------------------------
@patient_bp.route("/patient/reschedule/<int:appt_id>")
def reschedule(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if appt.patient_id != pat.id:
        flash("You cannot reschedule another patient's appointment.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    doc = appt.doctor

    days = _build_slot_grid_for_doctor(
        doc.id,
        current_patient_id=pat.id,
        current_appt=appt
    )

    return render_template(
        "patient_reschedule.html",
        patient=pat,
        appointment=appt,
        doctor=doc,
        days=days
    )


# -------------------------
# Reschedule: commit new slot
# -------------------------
@patient_bp.route("/patient/reschedule/<int:appt_id>/commit", methods=["POST"])
def reschedule_commit(appt_id):
    pat = _get_patient()
    if not pat:
        flash("Please log in as patient.", "danger")
        return redirect(url_for("web.login"))

    appt = Appointment.query.get_or_404(appt_id)

    if appt.patient_id != pat.id:
        flash("You cannot reschedule another patient's appointment.", "danger")
        return redirect(url_for("patient.patient_appointments"))

    date_str = request.form.get("date")
    time_str = request.form.get("start_time")

    if not date_str or not time_str:
        flash("Invalid slot selected.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        t = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        flash("Invalid date/time format.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    # If same slot, nothing to change
    if appt.date == d and appt.time == t:
        flash("Appointment remains in the same slot.", "info")
        return redirect(url_for("patient.patient_appointments"))

    # Check doctor availability
    avail = Availability.query.filter_by(
        doctor_id=appt.doctor_id,
        day=date_str,
        start_time=t
    ).first()
    if not avail:
        flash("Doctor is not available in that slot.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    # Check if slot already booked by someone else
    existing = Appointment.query.filter(
        Appointment.doctor_id == appt.doctor_id,
        Appointment.date == d,
        Appointment.time == t,
        func.lower(Appointment.status) != "cancelled",
        Appointment.id != appt.id
    ).first()
    if existing:
        flash("That slot is already booked.", "danger")
        return redirect(url_for("patient.reschedule", appt_id=appt.id))

    # All good: update appointment
    appt.date = d
    appt.time = t
    # keep status as is or reset to 'Booked'
    if func.lower(appt.status) == "completed":
        appt.status = "Booked"
    db.session.commit()

    flash("Appointment rescheduled successfully.", "success")
    return redirect(url_for("patient.patient_appointments"))
