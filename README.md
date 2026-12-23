# Darwin: Hospital Management System

A web app for running a hospital's appointments and treatment records, with separate dashboards for admins, doctors and patients. Built with Flask, SQLAlchemy and SQLite.

![Darwin home page](docs/home.png)

## Features

- **Admin:** manage doctors, patients and departments, and view appointments and patient histories.
- **Doctor:** set availability, see upcoming and past appointments, and record diagnoses, prescriptions and notes.
- **Patient:** search doctors, book, reschedule or cancel appointments, and view treatment history.
- **Booking checks:** a slot that is already taken can't be booked again.
- **Accounts:** role-based login with hashed passwords.

## Run it locally

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python create_db.py             # creates the database and the default admin
python app.py
```

Open http://127.0.0.1:5000. `create_db.py` sets the default admin login; change it before using the app for anything real.

## Project layout

| Path | Contents |
| --- | --- |
| `controllers/` | Routes for login, admin, doctors and patients |
| `models/` | Database models |
| `templates/`, `static/` | Pages and images |
| `create_db.py` | Database setup |

The full write-up is in the project report PDF in this repository.

Built by Antareep Ghosh for the IIT Madras BS in Data Science and Applications.
