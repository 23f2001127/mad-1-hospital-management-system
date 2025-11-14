#Importing Libraries
from flask import Blueprint, render_template

#Initialising blueprint for webpages
web=Blueprint('web', __name__)

#Home Page
@web.route('/')
def home():
    return render_template('index.html')

#Registration Page
@web.route('/register')
def register():
    return render_template('register.html')

#Login Page
@web.route('/login')
def login():
    return render_template('login.html')

#About Us Page
@web.route('/about_us')
def about_us():
    return render_template('about_us.html')

#Services Page
@web.route('/services')
def services():
    return render_template('services.html')

#Contact Us Page
@web.route('/contact_us')
def contact_us():
    return render_template('contact_us.html')
