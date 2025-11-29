# Controllers for Admin activities

#Importing all libraries
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db
from models.doctor import Doctor
from models.patient import Patient
from models.department import Department
from models.appointment import Appointment
from models.treatment import Treatment
from sqlalchemy import func
from werkzeug.security import generate_password_hash

#Defining web blueprint for admi 
web = Blueprint('web', __name__)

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

# Public pages
@web.route('/')
def home():
    return render_template('index.html')

@web.route('/register')
def register():
    return render_template('register.html')

@web.route('/login')
def login():
    return render_template('login.html')

@web.route('/about_us')
def about_us():
    return render_template('about_us.html')

@web.route('/services')
def services():
    return render_template('services.html')

@web.route('/contact_us')
def contact_us():
    return render_template('contact_us.html')


# Admin Dashboard 
@web.route('/admin_dashboard')
@login_required(role="admin")
def admin_dashboard():
    try:
        doctors_count = Doctor.query.filter_by(is_blacklisted=False).count()
        patients_count = Patient.query.filter_by(is_blacklisted=False).count()
    except Exception:
        doctors_count = Doctor.query.count()
        patients_count = Patient.query.count()

    total_active_appointments = Appointment.query.filter(func.lower(Appointment.status) != 'cancelled').count()
    completed = Appointment.query.filter(func.lower(Appointment.status) == 'completed').count()
    upcoming = total_active_appointments - completed
    return render_template(
        'admin_dashboard.html',
        doctors_count=doctors_count,
        patients_count=patients_count,
        appointments_count=total_active_appointments,
        completed_appts=completed,
        upcoming_appts=upcoming
    )

# Manage Doctors
@web.route('/admin_dashboard/mod_doc', methods=['GET'])
@login_required(role="admin")
def mod_doc():
    doc_id = request.args.get('id', '').strip()
    doc_name = request.args.get('name', '').strip()
    doc_spec = request.args.get('specialisation', '').strip()

    query = Doctor.query

    if hasattr(Doctor, 'is_blacklisted'):
        query = query.filter_by(is_blacklisted=False)

    if doc_id:
        if doc_id.isdigit():
            query = query.filter(Doctor.id == int(doc_id))
        else:
            query = query.filter(Doctor.id == -1)

    if doc_name:
        query = query.filter(Doctor.name.ilike(f"%{doc_name}%"))

    if doc_spec:
        query = query.join(Department, Doctor.specialization_id == Department.id, isouter=True)\
                     .filter(Department.name.ilike(f"%{doc_spec}%"))

    doctors = query.all()

    docs_for_template = []
    for d in doctors:
        dept_name = d.department.name if hasattr(d, "department") and d.department else ""
        docs_for_template.append({
            'id': d.id,
            'name': d.name,
            'age': d.age,
            'username': d.username,
            'specialisation': dept_name
        })

    try:
        blacklisted_count = Doctor.query.filter_by(is_blacklisted=True).count()
    except Exception:
        blacklisted_count = 0

    total_doctors = Doctor.query.filter_by(is_blacklisted=False).count() \
        if hasattr(Doctor, 'is_blacklisted') else Doctor.query.count()

    return render_template(
        'mod_doc.html',
        doctors=docs_for_template,
        total_doctors=total_doctors,
        blacklisted_count=blacklisted_count
    )

@web.route('/admin_dashboard/mod_doc/add', methods=['POST'])
@login_required(role="admin")
def mod_doc_add():
    name = request.form.get('name')
    age = request.form.get('age')
    specialisation = request.form.get('specialisation')
    username = request.form.get('username')
    password = request.form.get('password')
    if not (name and age and username and password):
        flash("Please fill all required fields", "danger")
        return redirect(url_for('web.mod_doc'))

    hashed = generate_password_hash(password)

    dep = None
    if specialisation:
        dep = Department.query.filter(func.lower(Department.name) == specialisation.lower()).first()
        if not dep:
            dep = Department(name=specialisation)
            db.session.add(dep)
            db.session.commit()

    new_doc = Doctor(
        name=name,
        age=int(age),
        username=username,
        password=hashed,
        specialization_id=dep.id if dep else None
    )
    db.session.add(new_doc)
    db.session.commit()
    flash("Doctor added successfully", "success")
    return redirect(url_for('web.mod_doc'))


@web.route('/admin_dashboard/mod_doc/update/<int:doc_id>', methods=['POST'])
@login_required(role="admin")
def mod_doc_update(doc_id):
    doc = Doctor.query.get_or_404(doc_id)
    doc.name = request.form.get('name') or doc.name
    doc.age = int(request.form.get('age') or doc.age)
    doc.username = request.form.get('username') or doc.username

    specialisation = request.form.get('specialisation')
    if specialisation:
        dep = Department.query.filter(func.lower(Department.name) == specialisation.lower()).first()
        if not dep:
            dep = Department(name=specialisation)
            db.session.add(dep)
            db.session.commit()
        doc.specialization_id = dep.id

    db.session.commit()
    flash("Doctor updated", "success")
    return redirect(url_for('web.mod_doc'))


@web.route('/admin_dashboard/mod_doc/delete/<int:doc_id>', methods=['POST'])
@login_required(role="admin")
def mod_doc_delete(doc_id):
    doc = Doctor.query.get_or_404(doc_id)
    if hasattr(Doctor, 'is_blacklisted'):
        doc.is_blacklisted = True
        db.session.commit()
    else:
        db.session.delete(doc)
        db.session.commit()
    flash("Doctor removed/blacklisted", "warning")
    return redirect(url_for('web.mod_doc'))

# Manage Departments 
@web.route('/admin_dashboard/mod_dept', methods=['GET'])
@login_required(role="admin")
def mod_dept():
    q = request.args.get('search', '').strip()

    if q:
        depts = Department.query.filter(Department.name.ilike(f"%{q}%")).all()
    else:
        depts = Department.query.all()

    dept_list = []
    for d in depts:
        try:
            count = Doctor.query.filter_by(
                specialization_id=d.id,
                is_blacklisted=False
            ).count()
        except:
            count = Doctor.query.filter_by(specialization_id=d.id).count()

        dept_list.append({
            'id': d.id,
            'name': d.name,
            'doctor_count': count
        })

    total_doctors = Doctor.query.filter_by(is_blacklisted=False).count() \
        if hasattr(Doctor, 'is_blacklisted') else Doctor.query.count()

    total_departments = Department.query.count()

    return render_template(
        'mod_dept.html',
        departments=dept_list,
        total_doctors=total_doctors,
        total_departments=total_departments
    )


@web.route('/admin_dashboard/mod_dept/view/<string:dept_name>')
@login_required(role="admin")
def mod_dept_view(dept_name):
    dept = Department.query.filter(func.lower(Department.name) == dept_name.lower()).first_or_404()
    doctors = Doctor.query.filter_by(
        specialization_id=dept.id,
        is_blacklisted=False
    ).all() if hasattr(Doctor, 'is_blacklisted') else Doctor.query.filter_by(specialization_id=dept.id).all()

    return render_template('dept_doctors.html', dept=dept, doctors=doctors)

# Manage Patients 
@web.route('/admin_dashboard/mod_pat', methods=['GET'])
@login_required(role="admin")
def mod_pat():
    name_q = request.args.get('name', '').strip()
    id_q = request.args.get('patient_id', '').strip()
    contact_q = request.args.get('contact', '').strip()

    query = Patient.query

    if hasattr(Patient, 'is_blacklisted'):
        query = query.filter_by(is_blacklisted=False)

    if name_q:
        query = query.filter(Patient.name.ilike(f"%{name_q}%"))

    if id_q:
        if id_q.isdigit():
            query = query.filter(Patient.id == int(id_q))
        else:
            query = query.filter(Patient.id == -1)

    if contact_q:
        query = query.filter(Patient.contact.ilike(f"%{contact_q}%"))

    patients = query.all()

    total_patients = Patient.query.filter_by(is_blacklisted=False).count() \
        if hasattr(Patient, 'is_blacklisted') else Patient.query.count()

    blacklisted_patients = Patient.query.filter_by(is_blacklisted=True).count() \
        if hasattr(Patient, 'is_blacklisted') else 0

    return render_template(
        'mod_pat.html',
        patients=patients,
        total_patients=total_patients,
        blacklisted_patients=blacklisted_patients
    )


@web.route('/admin_dashboard/add_patient', methods=['POST'])
@login_required(role="admin")
def add_patient():
    name = request.form.get('name')
    age = request.form.get('age')
    username = request.form.get('username')
    contact = request.form.get('contact')
    address = request.form.get('address')
    password = request.form.get('password', 'password')

    if not (name and age and username):
        flash("Name, age, and username required", "danger")
        return redirect(url_for('web.mod_pat'))

    new_p = Patient(
        name=name,
        age=int(age),
        username=username,
        password=password,
        contact=contact,
        address=address
    )

    db.session.add(new_p)
    db.session.commit()
    flash("Patient added", "success")
    return redirect(url_for('web.mod_pat'))


@web.route('/admin_dashboard/update_patient/<int:pat_id>', methods=['POST'])
@login_required(role="admin")
def update_patient(pat_id):
    pat = Patient.query.get_or_404(pat_id)
    pat.name = request.form.get('name') or pat.name
    pat.age = int(request.form.get('age') or pat.age)
    pat.username = request.form.get('username') or pat.username
    pat.contact = request.form.get('contact') or pat.contact
    pat.address = request.form.get('address') or pat.address

    db.session.commit()
    flash("Patient updated", "success")
    return redirect(url_for('web.mod_pat'))


@web.route('/admin_dashboard/delete_patient/<int:pat_id>', methods=['POST'])
@login_required(role="admin")
def delete_patient(pat_id):
    pat = Patient.query.get_or_404(pat_id)

    if hasattr(Patient, 'is_blacklisted'):
        pat.is_blacklisted = True
    else:
        db.session.delete(pat)

    db.session.commit()
    flash("Patient removed", "warning")
    return redirect(url_for('web.mod_pat'))

# Manage Appointments 
@web.route('/admin_dashboard/mod_appt')
@login_required(role="admin")
def mod_appt():
    results = (
        db.session.query(Appointment)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .join(Patient, Appointment.patient_id == Patient.id)
        .join(Department, Doctor.specialization_id == Department.id, isouter=True)
        .order_by(Appointment.date.desc(), Appointment.time.desc())
        .add_entity(Doctor)
        .add_entity(Patient)
        .add_entity(Department)
        .all()
    )
    
    appointments = results

    total_appointments = Appointment.query.count()
    completed = Appointment.query.filter(func.lower(Appointment.status) == 'completed').count()
    cancelled = Appointment.query.filter(func.lower(Appointment.status) == 'cancelled').count()
    upcoming = total_appointments - completed - cancelled

    return render_template(
        'mod_appt.html',
        appointments=appointments,
        total_appointments=total_appointments,
        completed_appointments=completed,
        upcoming_appointments=upcoming,
        cancelled_appointments=cancelled
    )

# Patient History and detail views
@web.route('/admin_dashboard/patient_history/<int:patient_id>')
@login_required(role="admin")
def admin_patient_history(patient_id):
    pat = Patient.query.get_or_404(patient_id)

    appointments = Appointment.query.filter_by(patient_id=patient_id).order_by(
        Appointment.date.desc(),
        Appointment.time.desc()
    ).all()

    return render_template(
        "patient_history_admin.html",
        patient=pat,
        appointments=appointments
    )


@web.route('/admin_dashboard/patient_history/<int:patient_id>/diagnosis/<int:appt_id>')
@login_required(role="admin")
def admin_view_diagnosis(patient_id, appt_id):
    pat = Patient.query.get_or_404(patient_id)
    appt = Appointment.query.get_or_404(appt_id)
    tr = appt.treatment

    return render_template(
        "admin_view_detail.html",
        patient=pat,
        appointment=appt,
        title="Diagnosis",
        content=tr.diagnosis if tr else "",
        back_url=url_for("web.admin_patient_history", patient_id=patient_id)
    )


@web.route('/admin_dashboard/patient_history/<int:patient_id>/prescription/<int:appt_id>')
@login_required(role="admin")
def admin_view_prescription(patient_id, appt_id):
    pat = Patient.query.get_or_404(patient_id)
    appt = Appointment.query.get_or_404(appt_id)
    tr = appt.treatment

    return render_template(
        "admin_view_detail.html",
        patient=pat,
        appointment=appt,
        title="Prescription",
        content=tr.prescription if tr else "",
        back_url=url_for("web.admin_patient_history", patient_id=patient_id)
    )


@web.route('/admin_dashboard/patient_history/<int:patient_id>/notes/<int:appt_id>')
@login_required(role="admin")
def admin_view_notes(patient_id, appt_id):
    pat = Patient.query.get_or_404(patient_id)
    appt = Appointment.query.get_or_404(appt_id)
    tr = appt.treatment

    return render_template(
        "admin_view_detail.html",
        patient=pat,
        appointment=appt,
        title="Notes",
        content=tr.notes if tr else "",
        back_url=url_for("web.admin_patient_history", patient_id=patient_id)
    )
