from flask import Flask, render_template, request, redirect, url_for, flash, session, g, Response, send_from_directory, send_file, jsonify
import os
from werkzeug.utils import secure_filename
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from io import BytesIO
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv
import csv
from functools import wraps

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-me-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///chmms.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File upload configuration
UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'uploads')
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx'}
MAX_CONTENT_LENGTH = int(os.environ.get('MAX_CONTENT_LENGTH', 16 * 1024 * 1024))  # 16MB default
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create upload directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'contracts'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'photos'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'reports'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'training'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'expenses'), exist_ok=True)

db = SQLAlchemy(app)

# Models
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True)
    id_number = db.Column(db.String(60), nullable=False, unique=True)
    role = db.Column(db.String(30), nullable=False)
    region = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Active')
    employment_date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    contract_type = db.Column(db.String(30), nullable=False, default='commission')
    cv_path = db.Column(db.String(255))

    def __repr__(self):
        return f"<Employee {self.full_name}>"

class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    area_id = db.Column(db.Integer, db.ForeignKey('area.id'), nullable=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    area = db.Column(db.String(120), nullable=False)
    businesses_visited = db.Column(db.Integer, nullable=False)
    website_pitches = db.Column(db.Integer, default=0)
    pos_pitches = db.Column(db.Integer, default=0)
    hotel_pitches = db.Column(db.Integer, default=0)
    digital_pitches = db.Column(db.Integer, default=0)
    leads_generated = db.Column(db.Integer, default=0)
    meetings_booked = db.Column(db.Integer, default=0)
    installations_scheduled = db.Column(db.Integer, default=0)
    feedback = db.Column(db.Text)
    notes = db.Column(db.Text)
    photos = db.Column(db.String(255))

    employee = db.relationship('Employee', backref=db.backref('reports', lazy=True))
    area = db.relationship('Area', backref=db.backref('reports', lazy=True))

class Meeting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_name = db.Column(db.String(120), nullable=False)
    business_name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    assigned_staff_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    date_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Pending')
    notes = db.Column(db.Text)

    assigned_staff = db.relationship('Employee', backref=db.backref('meetings', lazy=True))


class Area(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    city = db.Column(db.String(120), nullable=True)
    zone = db.Column(db.String(120), nullable=True)
    center_lat = db.Column(db.Float, nullable=True)
    center_lng = db.Column(db.Float, nullable=True)
    radius_m = db.Column(db.Integer, nullable=True, default=500)

    def __repr__(self):
        return f"<Area {self.name}>"


class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    area_id = db.Column(db.Integer, db.ForeignKey('area.id'), nullable=False)
    target_description = db.Column(db.String(255), nullable=True)
    assigned_date = db.Column(db.Date, nullable=False, default=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('assignments', lazy=True))
    area = db.relationship('Area', backref=db.backref('assignments', lazy=True))


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default='field_agent')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def generate_api_token(self):
        """Generate a simple API token (in production, use JWT)"""
        import secrets
        token = secrets.token_hex(32)
        # In a real implementation, you'd store this token securely
        # For now, we'll just return it - in production, save to database
        return token

    @staticmethod
    def verify_api_token(token):
        """Verify API token (simplified implementation)"""
        # In production, you'd check against stored tokens in database
        # For now, just return a dummy user - this needs proper implementation
        return User.query.filter_by(role='admin').first()  # Simplified for demo


class Visit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    planned_date = db.Column(db.Date, nullable=False)
    planned_time = db.Column(db.DateTime, nullable=True)
    actual_checkin = db.Column(db.DateTime, nullable=True)
    actual_checkout = db.Column(db.DateTime, nullable=True)
    client_name = db.Column(db.String(120), nullable=False)
    client_location = db.Column(db.String(120), nullable=False)
    client_lat = db.Column(db.Float, nullable=True)
    client_lng = db.Column(db.Float, nullable=True)
    outcome = db.Column(db.String(30), nullable=False, default='follow-up')
    leads = db.Column(db.Integer, default=0)
    sales_value = db.Column(db.Float, default=0.0)
    notes = db.Column(db.String(512))
    photo_path = db.Column(db.String(255))
    signature_path = db.Column(db.String(255))
    approved = db.Column(db.Boolean, default=False)
    area_id = db.Column(db.Integer, db.ForeignKey('area.id'), nullable=True)

    employee = db.relationship('Employee', backref=db.backref('visits', lazy=True))
    area = db.relationship('Area', backref=db.backref('visits', lazy=True))

    def duration_minutes(self):
        if self.actual_checkin and self.actual_checkout:
            return (self.actual_checkout - self.actual_checkin).total_seconds() / 60.0
        return None

    def is_checkin_fresh(self, now=None):
        from datetime import datetime
        now = now or datetime.utcnow()
        return self.actual_checkin and (now - self.actual_checkin).total_seconds() < 60 * 60 * 6

class Alert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)  # geo_fence, time_anomaly, performance, system
    severity = db.Column(db.String(20), nullable=False, default='medium')  # low, medium, high, critical
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=True)
    visit_id = db.Column(db.Integer, db.ForeignKey('visit.id'), nullable=True)
    area_id = db.Column(db.Integer, db.ForeignKey('area.id'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='active')  # active, resolved, dismissed

    employee = db.relationship('Employee', backref=db.backref('alerts', lazy=True))
    visit = db.relationship('Visit', backref=db.backref('alerts', lazy=True))
    area = db.relationship('Area', backref=db.backref('alerts', lazy=True))
    resolver = db.relationship('User', backref=db.backref('resolved_alerts', lazy=True))

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    category = db.Column(db.String(50), nullable=False)  # travel, meals, supplies, etc.
    description = db.Column(db.Text, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='USD')
    expense_date = db.Column(db.Date, nullable=False)
    receipt_path = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending, approved, rejected
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('expenses', lazy=True))
    approver = db.relationship('User', backref=db.backref('approved_expenses', lazy=True))

class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(10), nullable=False)  # pdf, img, doc, etc.
    category = db.Column(db.String(50), nullable=False)  # contracts, photos, reports, training, expenses
    description = db.Column(db.Text)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=True)
    visit_id = db.Column(db.Integer, db.ForeignKey('visit.id'), nullable=True)
    report_id = db.Column(db.Integer, db.ForeignKey('report.id'), nullable=True)
    expense_id = db.Column(db.Integer, db.ForeignKey('expense.id'), nullable=True)
    is_public = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    uploader = db.relationship('User', backref=db.backref('uploaded_documents', lazy=True))
    employee = db.relationship('Employee', backref=db.backref('documents', lazy=True))
    visit = db.relationship('Visit', backref=db.backref('documents', lazy=True))
    report = db.relationship('Report', backref=db.backref('documents', lazy=True))

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)  # create, update, delete, login, etc.
    resource_type = db.Column(db.String(50), nullable=False)  # employee, visit, report, etc.
    resource_id = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('audit_logs', lazy=True))

# Calendar Integration Models
class CalendarSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    google_calendar_id = db.Column(db.String(255))
    access_token = db.Column(db.Text)
    refresh_token = db.Column(db.Text)
    token_expiry = db.Column(db.DateTime)
    sync_enabled = db.Column(db.Boolean, default=False)
    last_sync = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('calendar_settings', lazy=True))

class CalendarEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    google_event_id = db.Column(db.String(255))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(255))
    event_type = db.Column(db.String(50))  # meeting, visit, personal
    related_id = db.Column(db.Integer)  # ID of related meeting/visit
    synced = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('calendar_events', lazy=True))

# Performance Management Models
class PerformanceGoal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))  # individual, team, organizational
    target_value = db.Column(db.Float)
    current_value = db.Column(db.Float, default=0)
    unit = db.Column(db.String(20))  # percentage, number, currency
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='active')  # active, completed, cancelled
    priority = db.Column(db.String(10), default='medium')  # low, medium, high
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('performance_goals', lazy=True))
    creator = db.relationship('User', backref=db.backref('created_goals', lazy=True))

class PerformanceReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    review_type = db.Column(db.String(50))  # annual, quarterly, probation, project
    review_period_start = db.Column(db.Date, nullable=False)
    review_period_end = db.Column(db.Date, nullable=False)
    overall_rating = db.Column(db.Float)  # 1-5 scale
    strengths = db.Column(db.Text)
    areas_for_improvement = db.Column(db.Text)
    goals_achieved = db.Column(db.Text)
    development_plan = db.Column(db.Text)
    reviewer_comments = db.Column(db.Text)
    employee_comments = db.Column(db.Text)
    status = db.Column(db.String(20), default='draft')  # draft, submitted, reviewed, completed
    submitted_at = db.Column(db.DateTime)
    reviewed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('performance_reviews', lazy=True))
    reviewer = db.relationship('User', backref=db.backref('performance_reviews', lazy=True))

class Feedback360(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    relationship_type = db.Column(db.String(50))  # supervisor, peer, subordinate, other
    communication_rating = db.Column(db.Integer)  # 1-5
    teamwork_rating = db.Column(db.Integer)  # 1-5
    leadership_rating = db.Column(db.Integer)  # 1-5
    technical_skills_rating = db.Column(db.Integer)  # 1-5
    strengths = db.Column(db.Text)
    areas_for_improvement = db.Column(db.Text)
    comments = db.Column(db.Text)
    is_anonymous = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='pending')  # pending, submitted, viewed
    submitted_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('feedback_received', lazy=True))
    reviewer = db.relationship('User', backref=db.backref('feedback_given', lazy=True))

# Time Tracking Models
class TimeEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True)
    task_description = db.Column(db.String(200), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    duration_hours = db.Column(db.Float)
    billable = db.Column(db.Boolean, default=True)
    category = db.Column(db.String(50))  # work, meeting, training, break, etc.
    status = db.Column(db.String(20), default='active')  # active, paused, completed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('time_entries', lazy=True))

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    client_name = db.Column(db.String(100))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    budget = db.Column(db.Float)
    status = db.Column(db.String(20), default='active')  # active, completed, cancelled
    manager_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    manager = db.relationship('User', backref=db.backref('managed_projects', lazy=True))
    time_entries = db.relationship('TimeEntry', backref='project', lazy=True)

# Recruitment Models
class JobPosting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(50))
    location = db.Column(db.String(100))
    employment_type = db.Column(db.String(20))  # full-time, part-time, contract
    salary_range = db.Column(db.String(50))
    description = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text)
    responsibilities = db.Column(db.Text)
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    closing_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='open')  # open, closed, filled
    posted_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    poster = db.relationship('User', backref=db.backref('job_postings', lazy=True))
    applications = db.relationship('JobApplication', backref='job_posting', lazy=True)

class JobApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_posting_id = db.Column(db.Integer, db.ForeignKey('job_posting.id'), nullable=False)
    applicant_name = db.Column(db.String(100), nullable=False)
    applicant_email = db.Column(db.String(100), nullable=False)
    applicant_phone = db.Column(db.String(20))
    resume_path = db.Column(db.String(255))
    cover_letter = db.Column(db.Text)
    experience_years = db.Column(db.Integer)
    current_salary = db.Column(db.String(50))
    expected_salary = db.Column(db.String(50))
    status = db.Column(db.String(20), default='submitted')  # submitted, reviewed, interviewed, rejected, accepted
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))

    reviewer = db.relationship('User', backref=db.backref('reviewed_applications', lazy=True))

class Interview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('job_application.id'), nullable=False)
    interviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    interview_date = db.Column(db.DateTime, nullable=False)
    interview_type = db.Column(db.String(50))  # phone, video, in-person
    notes = db.Column(db.Text)
    rating = db.Column(db.Integer)  # 1-5
    recommendation = db.Column(db.String(20))  # reject, consider, accept
    status = db.Column(db.String(20), default='scheduled')  # scheduled, completed, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    application = db.relationship('JobApplication', backref=db.backref('interviews', lazy=True))
    interviewer = db.relationship('User', backref=db.backref('interviews', lazy=True))

# System Configuration Models
class SystemConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    config_key = db.Column(db.String(100), nullable=False, unique=True)
    config_value = db.Column(db.Text)
    config_type = db.Column(db.String(20))  # string, integer, boolean, json
    description = db.Column(db.Text)
    category = db.Column(db.String(50))  # general, security, email, api, etc.
    is_public = db.Column(db.Boolean, default=False)
    updated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    updater = db.relationship('User', backref=db.backref('config_updates', lazy=True))

class APIKey(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    key_hash = db.Column(db.String(255), nullable=False)
    permissions = db.Column(db.Text)  # JSON string of permissions
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    expires_at = db.Column(db.DateTime)
    last_used = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    creator = db.relationship('User', backref=db.backref('api_keys', lazy=True))

# Customer Insights Models
class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    company = db.Column(db.String(100))
    industry = db.Column(db.String(50))
    location = db.Column(db.String(100))
    customer_type = db.Column(db.String(20))  # prospect, active, inactive, vip
    total_revenue = db.Column(db.Float, default=0)
    lifetime_value = db.Column(db.Float, default=0)
    first_contact = db.Column(db.DateTime, default=datetime.utcnow)
    last_contact = db.Column(db.DateTime, default=datetime.utcnow)
    assigned_to = db.Column(db.Integer, db.ForeignKey('employee.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    assigned_employee = db.relationship('Employee', backref=db.backref('customers', lazy=True))
    interactions = db.relationship('CustomerInteraction', backref='customer', lazy=True)

class CustomerInteraction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    interaction_type = db.Column(db.String(50))  # call, email, meeting, visit, demo
    interaction_date = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer)
    outcome = db.Column(db.String(100))
    notes = db.Column(db.Text)
    sentiment = db.Column(db.String(20))  # positive, neutral, negative
    follow_up_required = db.Column(db.Boolean, default=False)
    follow_up_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    employee = db.relationship('Employee', backref=db.backref('customer_interactions', lazy=True))

# Inventory Tracking Models
class InventoryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    sku = db.Column(db.String(50), unique=True)
    unit_cost = db.Column(db.Float)
    unit_price = db.Column(db.Float)
    current_stock = db.Column(db.Integer, default=0)
    minimum_stock = db.Column(db.Integer, default=0)
    maximum_stock = db.Column(db.Integer)
    location = db.Column(db.String(100))
    supplier = db.Column(db.String(100))
    status = db.Column(db.String(20), default='active')  # active, discontinued
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class InventoryTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('inventory_item.id'), nullable=False)
    transaction_type = db.Column(db.String(20))  # purchase, sale, adjustment, transfer
    quantity = db.Column(db.Integer, nullable=False)
    unit_cost = db.Column(db.Float)
    unit_price = db.Column(db.Float)
    total_value = db.Column(db.Float)
    reference_id = db.Column(db.Integer)  # related sale/visit ID
    notes = db.Column(db.Text)
    performed_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    transaction_date = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship('InventoryItem', backref=db.backref('transactions', lazy=True))
    performer = db.relationship('User', backref=db.backref('inventory_transactions', lazy=True))

# Backup/Recovery Models
class BackupLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    backup_type = db.Column(db.String(20))  # full, incremental, config
    filename = db.Column(db.String(255))
    file_size = db.Column(db.Integer)  # in bytes
    status = db.Column(db.String(20))  # success, failed, in_progress
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text)
    initiated_by = db.Column(db.Integer, db.ForeignKey('user.id'))

    initiator = db.relationship('User', backref=db.backref('backup_logs', lazy=True))

def log_audit_action(action, resource_type, resource_id=None, description=""):
    """Log an audit action"""
    try:
        audit_log = AuditLog(
            user_id=g.user.id if g.user else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            description=description,
            ip_address=request.remote_addr if request else None,
            user_agent=request.headers.get('User-Agent') if request else None
        )
        db.session.add(audit_log)
        db.session.commit()
    except Exception as e:
        # Don't let audit logging break the main functionality
        print(f"Audit logging error: {e}")
        db.session.rollback()

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_type(filename):
    """Get file type category"""
    ext = filename.rsplit('.', 1)[1].lower()
    if ext in ['pdf']:
        return 'pdf'
    elif ext in ['png', 'jpg', 'jpeg', 'gif']:
        return 'img'
    elif ext in ['doc', 'docx']:
        return 'doc'
    elif ext in ['xls', 'xlsx']:
        return 'xls'
    else:
        return 'other'

# Routes

def login_required(func):
    from functools import wraps
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if not g.user:
            flash('Please login first', 'warning')
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function


def role_required(*roles):
    from functools import wraps
    def decorator(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            if not g.user or g.user.role not in roles:
                flash('Access denied for your role', 'danger')
                return redirect(url_for('dashboard'))
            return func(*args, **kwargs)
        return wrapped
    return decorator


@app.before_request
def load_user():
    user_id = session.get('user_id')
    g.user = User.query.get(user_id) if user_id else None


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            log_audit_action('login', 'user', user.id, f'User {username} logged in successfully')
            flash('Logged in', 'success')
            return redirect(url_for('dashboard'))
        log_audit_action('login_failed', 'user', None, f'Failed login attempt for username: {username}')
        flash('Invalid credentials', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Logged out', 'info')
    return redirect(url_for('login'))
@app.route('/')
@login_required
def dashboard():
    total_employees = Employee.query.count()
    total_reports = Report.query.count()
    total_meetings = Meeting.query.count()
    total_visits = Visit.query.count()

    from datetime import date
    today = date.today()
    visits_today = Visit.query.filter(Visit.planned_date == today).count()

    total_leads = db.session.query(db.func.sum(Visit.leads)).scalar() or 0
    total_sales = db.session.query(db.func.sum(Visit.sales_value)).scalar() or 0.0
    conversion_rate = None
    if total_visits > 0:
        sale_count = Visit.query.filter(Visit.outcome == 'sale').count()
        conversion_rate = round(sale_count / total_visits * 100, 2)

    employee_scores = []
    for emp in Employee.query.all():
        emp_visits = len(emp.visits)
        emp_sales = sum(v.sales_value for v in emp.visits)
        emp_leads = sum(v.leads for v in emp.visits)
        activity = min(emp_visits / 10, 1.0) * 30
        results = min(emp_sales / 50000, 1.0) * 40
        behavior = min(emp_leads / (emp_visits or 1), 1.0) * 30
        score = round(activity + results + behavior, 1)
        employee_scores.append((emp.full_name, score, emp_visits, emp_leads, emp_sales))

    top_performers = sorted(employee_scores, key=lambda x: x[1], reverse=True)[:5]

    top_marketers = db.session.query(
        Employee.full_name,
        db.func.count(Report.id).label('report_count'),
        db.func.sum(Report.leads_generated).label('leads')
    ).join(Report).group_by(Employee.id).order_by(db.desc('leads')).limit(5).all()

    return render_template('dashboard.html',
                           total_employees=total_employees,
                           total_reports=total_reports,
                           total_meetings=total_meetings,
                           total_visits=total_visits,
                           visits_today=visits_today,
                           total_leads=total_leads,
                           total_sales=total_sales,
                           conversion_rate=conversion_rate,
                           top_performers=top_performers,
                           top_marketers=top_marketers)


@app.route('/visits')
@login_required
def visits_list():
    visits = Visit.query.order_by(Visit.planned_date.desc(), Visit.actual_checkin.desc().nullslast()).all()
    areas = Area.query.order_by(Area.name).all()
    visit_alerts = {v.id: verify_visit(v) for v in visits}
    return render_template('visits.html', visits=visits)


def distance_meters(lat1, lng1, lat2, lng2):
    import math
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371000
    phi1 = math.radians(lat1); phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1); dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return r * c


def verify_visit(visit):
    alerts = []
    if visit.area:
        if visit.area.center_lat and visit.area.center_lng and visit.client_lat and visit.client_lng:
            d = distance_meters(visit.area.center_lat, visit.area.center_lng, visit.client_lat, visit.client_lng)
            if d is not None and visit.area.radius_m and d > visit.area.radius_m:
                alerts.append('Geo-fence failure')
    elif visit.client_lat and visit.client_lng and visit.actual_checkin:
        # fallback simple distance check (self-location) no real GPS tracking yet
        d = distance_meters(visit.client_lat, visit.client_lng, visit.client_lat, visit.client_lng)
        if d is not None and d > 200:
            alerts.append('Geo-fence failure')
    if visit.actual_checkin and visit.actual_checkout and visit.actual_checkout < visit.actual_checkin:
        alerts.append('Negative duration')

    # Fake pattern: 10 or more checkins by same agent in 30-minute window
    if visit.employee_id and visit.actual_checkin:
        window_start = visit.actual_checkin - timedelta(minutes=30)
        count = Visit.query.filter(
            Visit.employee_id == visit.employee_id,
            Visit.actual_checkin >= window_start,
            Visit.actual_checkin <= visit.actual_checkin
        ).count()
        if count >= 10:
            alerts.append('Fake pattern alert: 10+ visits in 30 minutes')
    return alerts


@app.route('/visits/add', methods=['GET', 'POST'])
@login_required
@role_required('field_agent','supervisor','admin')
def visit_add():
    employees = Employee.query.order_by(Employee.full_name).all()
    areas = Area.query.order_by(Area.name).all()
    if request.method == 'POST':
        data = request.form
        import datetime
        visit = Visit(
            employee_id=int(data.get('employee_id')),
            planned_date=datetime.datetime.strptime(data.get('planned_date'), '%Y-%m-%d').date(),
            planned_time=datetime.datetime.strptime(data.get('planned_time'), '%Y-%m-%dT%H:%M') if data.get('planned_time') else None,
            actual_checkin=datetime.datetime.strptime(data.get('actual_checkin'), '%Y-%m-%dT%H:%M') if data.get('actual_checkin') else None,
            actual_checkout=datetime.datetime.strptime(data.get('actual_checkout'), '%Y-%m-%dT%H:%M') if data.get('actual_checkout') else None,
            client_name=data.get('client_name'),
            client_location=data.get('client_location'),
            client_lat=float(data.get('client_lat')) if data.get('client_lat') else None,
            client_lng=float(data.get('client_lng')) if data.get('client_lng') else None,
            outcome=data.get('outcome'),
            leads=int(data.get('leads') or 0),
            sales_value=float(data.get('sales_value') or 0),
            notes=data.get('notes'),
            area_id=int(data.get('area_id')) if data.get('area_id') else None
        )

        duplicate = Visit.query.filter_by(employee_id=visit.employee_id, client_name=visit.client_name, planned_date=visit.planned_date).first()
        if duplicate:
            flash('Potential duplicate visit record, please verify.', 'warning')

        alerts = verify_visit(visit)
        if alerts:
            flash('Validation alerts: ' + '; '.join(alerts), 'warning')

        db.session.add(visit)
        db.session.commit()
        flash('Visit logged', 'success')
        return redirect(url_for('visits_list'))
    return render_template('visit_form.html', employees=employees, areas=areas)


def login_required(func):
    from functools import wraps
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if not g.user:
            flash('Please login first', 'warning')
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function


def role_required(*roles):
    from functools import wraps
    def decorator(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            if not g.user or g.user.role not in roles:
                flash('Access denied for your role', 'danger')
                return redirect(url_for('dashboard'))
            return func(*args, **kwargs)
        return wrapped
    return decorator


def api_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid token'}), 401

        token = auth_header.split(' ')[1]
        user = User.verify_api_token(token)
        if not user:
            return jsonify({'error': 'Invalid token'}), 401

        g.user = user
        return f(*args, **kwargs)
    return decorated_function


@app.route('/employees')
@login_required
@role_required('admin','hr')
def employees_list():
    # Get query parameters
    search = request.args.get('search', '').strip()
    role_filter = request.args.get('role', '').strip()
    status_filter = request.args.get('status', '').strip()
    region_filter = request.args.get('region', '').strip()

    # Build query
    query = Employee.query

    # Apply search filter
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Employee.full_name.ilike(search_term),
                Employee.email.ilike(search_term),
                Employee.phone.ilike(search_term),
                Employee.id_number.ilike(search_term)
            )
        )

    # Apply role filter
    if role_filter:
        query = query.filter(Employee.role == role_filter)

    # Apply status filter
    if status_filter:
        query = query.filter(Employee.status == status_filter)

    # Apply region filter
    if region_filter:
        query = query.filter(Employee.region == region_filter)

    # Get employees and regions for filter dropdown
    employees = query.order_by(Employee.full_name).all()
    regions = db.session.query(Employee.region).distinct().order_by(Employee.region).all()
    regions = [r[0] for r in regions if r[0]]

    return render_template('employees.html', employees=employees, regions=regions)

@app.route('/employees/bulk-action', methods=['POST'])
@login_required
@role_required('admin','hr')
def bulk_employee_action():
    action = request.form.get('action')
    employee_ids = request.form.getlist('employee_ids')

    if not employee_ids:
        flash('No employees selected', 'warning')
        return redirect(url_for('employees_list'))

    employees = Employee.query.filter(Employee.id.in_(employee_ids)).all()

    if action == 'activate':
        for emp in employees:
            emp.status = 'Active'
        log_audit_action('bulk_update', 'employee', None, f'Activated {len(employees)} employees: {[emp.full_name for emp in employees]}')
        flash(f'Activated {len(employees)} employees', 'success')
    elif action == 'deactivate':
        for emp in employees:
            emp.status = 'Inactive'
        log_audit_action('bulk_update', 'employee', None, f'Deactivated {len(employees)} employees: {[emp.full_name for emp in employees]}')
        flash(f'Deactivated {len(employees)} employees', 'success')
    elif action == 'delete':
        employee_names = [emp.full_name for emp in employees]
        for emp in employees:
            db.session.delete(emp)
        log_audit_action('bulk_delete', 'employee', None, f'Deleted {len(employees)} employees: {employee_names}')
        flash(f'Deleted {len(employees)} employees', 'success')

    db.session.commit()
    return redirect(url_for('employees_list'))

@app.route('/employees/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def employee_add():
    if request.method == 'POST':
        data = request.form
        emp = Employee(
            full_name=data.get('full_name'),
            phone=data.get('phone'),
            email=data.get('email'),
            id_number=data.get('id_number'),
            role=data.get('role'),
            region=data.get('region'),
            status=data.get('status'),
            employment_date=datetime.strptime(data.get('employment_date'), '%Y-%m-%d').date() if data.get('employment_date') else datetime.utcnow().date(),
            contract_type=data.get('contract_type')
        )
        db.session.add(emp)
        db.session.commit()
        log_audit_action('create', 'employee', emp.id, f'Created employee: {emp.full_name}')
        flash('Employee added', 'success')
        return redirect(url_for('employees_list'))
    return render_template('employee_form.html', action='Add')

@app.route('/employees/edit/<int:emp_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def employee_edit(emp_id):
    emp = Employee.query.get_or_404(emp_id)
    if request.method == 'POST':
        data = request.form
        emp.full_name = data.get('full_name')
        emp.phone = data.get('phone')
        emp.email = data.get('email')
        emp.id_number = data.get('id_number')
        emp.role = data.get('role')
        emp.region = data.get('region')
        emp.status = data.get('status')
        emp.employment_date = datetime.strptime(data.get('employment_date'), '%Y-%m-%d').date() if data.get('employment_date') else emp.employment_date
        emp.contract_type = data.get('contract_type')
        db.session.commit()
        flash('Employee updated', 'success')
        return redirect(url_for('employees_list'))
    return render_template('employee_form.html', action='Edit', employee=emp)

@app.route('/employees/delete/<int:emp_id>', methods=['POST'])
@login_required
@role_required('admin','hr')
def employee_delete(emp_id):
    emp = Employee.query.get_or_404(emp_id)
    db.session.delete(emp)
    db.session.commit()
    flash('Employee deleted', 'danger')
    return redirect(url_for('employees_list'))


@app.route('/areas')
@login_required
@role_required('admin','hr')
def areas_list():
    areas = Area.query.order_by(Area.name).all()
    return render_template('areas.html', areas=areas)


@app.route('/areas/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def area_add():
    if request.method == 'POST':
        data = request.form
        area = Area(
            name=data.get('name'),
            city=data.get('city'),
            zone=data.get('zone'),
            center_lat=float(data.get('center_lat') or 0) if data.get('center_lat') else None,
            center_lng=float(data.get('center_lng') or 0) if data.get('center_lng') else None,
            radius_m=int(data.get('radius_m') or 500)
        )
        db.session.add(area)
        db.session.commit()
        flash('Area added', 'success')
        return redirect(url_for('areas_list'))
    return render_template('area_form.html', action='Add')


@app.route('/areas/edit/<int:area_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def area_edit(area_id):
    area = Area.query.get_or_404(area_id)
    if request.method == 'POST':
        data = request.form
        area.name = data.get('name')
        area.city = data.get('city')
        area.zone = data.get('zone')
        area.center_lat = float(data.get('center_lat')) if data.get('center_lat') else None
        area.center_lng = float(data.get('center_lng')) if data.get('center_lng') else None
        area.radius_m = int(data.get('radius_m') or 500)
        db.session.commit()
        flash('Area updated', 'success')
        return redirect(url_for('areas_list'))
    return render_template('area_form.html', action='Edit', area=area)


@app.route('/areas/delete/<int:area_id>', methods=['POST'])
@login_required
@role_required('admin','hr')
def area_delete(area_id):
    area = Area.query.get_or_404(area_id)
    db.session.delete(area)
    db.session.commit()
    flash('Area deleted', 'danger')
    return redirect(url_for('areas_list'))


@app.route('/assignments')
@login_required
@role_required('admin','hr')
def assignments_list():
    assignments = Assignment.query.order_by(Assignment.assigned_date.desc()).all()
    return render_template('assignments.html', assignments=assignments)


@app.route('/assignments/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def assignment_add():
    employees = Employee.query.order_by(Employee.full_name).all()
    areas = Area.query.order_by(Area.name).all()
    if request.method == 'POST':
        data = request.form
        asgn = Assignment(
            employee_id=int(data.get('employee_id')),
            area_id=int(data.get('area_id')),
            target_description=data.get('target_description'),
            assigned_date=datetime.strptime(data.get('assigned_date'), '%Y-%m-%d').date() if data.get('assigned_date') else datetime.utcnow().date()
        )
        db.session.add(asgn)
        db.session.commit()
        flash('Assignment created', 'success')
        return redirect(url_for('assignments_list'))
    return render_template('assignment_form.html', employees=employees, areas=areas)


@app.route('/reports')
@login_required
@role_required('field_agent','supervisor','admin')
def reports_list():
    reports = Report.query.order_by(Report.date.desc()).all()
    employees = Employee.query.order_by(Employee.full_name).all()
    areas = Area.query.order_by(Area.name).all()
    return render_template('reports.html', reports=reports, employees=employees)

@app.route('/reports/add', methods=['GET', 'POST'])
@login_required
@role_required('field_agent','supervisor','admin')
def report_add():
    employees = Employee.query.order_by(Employee.full_name).all()
    areas = Area.query.order_by(Area.name).all()
    if request.method == 'POST':
        data = request.form
        report = Report(
            employee_id=int(data.get('employee_id')),
            area_id=int(data.get('area_id')) if data.get('area_id') else None,
            date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
            area=data.get('area'),
            businesses_visited=int(data.get('businesses_visited')),
            website_pitches=int(data.get('website_pitches') or 0),
            pos_pitches=int(data.get('pos_pitches') or 0),
            hotel_pitches=int(data.get('hotel_pitches') or 0),
            digital_pitches=int(data.get('digital_pitches') or 0),
            leads_generated=int(data.get('leads_generated') or 0),
            meetings_booked=int(data.get('meetings_booked') or 0),
            installations_scheduled=int(data.get('installations_scheduled') or 0),
            feedback=data.get('feedback'),
            notes=data.get('notes')
        )
        db.session.add(report)
        db.session.commit()
        flash('Report submitted', 'success')
        return redirect(url_for('reports_list'))
    return render_template('report_form.html', employees=employees, areas=areas)

@app.route('/meetings')
@login_required
@role_required('supervisor','admin')
def meetings_list():
    meetings = Meeting.query.order_by(Meeting.date_time.desc()).all()
    employees = Employee.query.order_by(Employee.full_name).all()
    return render_template('meetings.html', meetings=meetings, employees=employees)

@app.route('/meetings/add', methods=['GET', 'POST'])
@login_required
@role_required('supervisor','admin')
def meeting_add():
    employees = Employee.query.order_by(Employee.full_name).all()
    if request.method == 'POST':
        data = request.form
        meeting = Meeting(
            client_name=data.get('client_name'),
            business_name=data.get('business_name'),
            location=data.get('location'),
            assigned_staff_id=int(data.get('assigned_staff_id')),
            date_time=datetime.strptime(data.get('date_time'), '%Y-%m-%dT%H:%M'),
            status=data.get('status'),
            notes=data.get('notes')
        )
        db.session.add(meeting)
        db.session.commit()
        flash('Meeting scheduled', 'success')
        return redirect(url_for('meetings_list'))
    return render_template('meeting_form.html', employees=employees)

@app.route('/meetings/update_status/<int:meeting_id>', methods=['POST'])
@login_required
@role_required('supervisor','admin')
def meeting_update_status(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    new_status = request.form.get('status')
    if new_status in ('Pending', 'Completed', 'Cancelled'):
        meeting.status = new_status
        db.session.commit()
        flash('Meeting status updated', 'success')
    return redirect(url_for('meetings_list'))

# Alert Routes
@app.route('/alerts')
@login_required
def alerts_list():
    page = request.args.get('page', 1, type=int)
    per_page = 20

    query = Alert.query

    # Filter by status
    status_filter = request.args.get('status', 'active')
    if status_filter != 'all':
        query = query.filter(Alert.status == status_filter)

    # Filter by type
    type_filter = request.args.get('type', '')
    if type_filter:
        query = query.filter(Alert.type == type_filter)

    alerts = query.order_by(Alert.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    alert_types = db.session.query(Alert.type).distinct().all()
    alert_types = [t[0] for t in alert_types]

    return render_template('alerts.html', alerts=alerts, alert_types=alert_types)

@app.route('/alerts/<int:alert_id>/resolve', methods=['POST'])
@login_required
def alert_resolve(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    alert.status = 'resolved'
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = g.user.id
    db.session.commit()
    flash('Alert resolved', 'success')
    return redirect(url_for('alerts_list'))

@app.route('/alerts/<int:alert_id>/dismiss', methods=['POST'])
@login_required
@role_required('admin','supervisor')
def alert_dismiss(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    alert.status = 'dismissed'
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = g.user.id
    db.session.commit()
    flash('Alert dismissed', 'success')
    return redirect(url_for('alerts_list'))

# Document Management Routes
@app.route('/documents')
@login_required
def documents_list():
    page = request.args.get('page', 1, type=int)
    per_page = 20

    query = Document.query

    # Filter by category
    category_filter = request.args.get('category', '')
    if category_filter:
        query = query.filter(Document.category == category_filter)

    # Filter by employee
    employee_filter = request.args.get('employee_id', '')
    if employee_filter:
        query = query.filter(Document.employee_id == employee_filter)

    # Search by filename or description
    search = request.args.get('search', '').strip()
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Document.original_filename.ilike(search_term),
                Document.description.ilike(search_term)
            )
        )

    # Apply access control - users can only see their own documents unless admin
    if g.user.role not in ['admin', 'hr']:
        query = query.filter(
            db.or_(
                Document.uploaded_by == g.user.id,
                Document.is_public == True
            )
        )

    documents = query.order_by(Document.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    # Get filter options
    categories = db.session.query(Document.category).distinct().order_by(Document.category).all()
    categories = [c[0] for c in categories]

    employees = Employee.query.filter(Employee.status == 'Active').order_by(Employee.full_name).all()

    return render_template('documents.html',
                         documents=documents,
                         categories=categories,
                         employees=employees)

@app.route('/documents/upload', methods=['GET', 'POST'])
@login_required
def document_upload():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected', 'danger')
            return redirect(request.url)

        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'danger')
            return redirect(request.url)

        if not allowed_file(file.filename):
            flash('File type not allowed', 'danger')
            return redirect(request.url)

        # Get form data
        category = request.form.get('category')
        description = request.form.get('description', '')
        employee_id = request.form.get('employee_id')
        is_public = request.form.get('is_public') == 'on'

        if not category:
            flash('Category is required', 'danger')
            return redirect(request.url)

        # Secure the filename
        filename = secure_filename(file.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S_')
        unique_filename = timestamp + filename

        # Create category directory if it doesn't exist
        category_dir = os.path.join(app.config['UPLOAD_FOLDER'], category)
        os.makedirs(category_dir, exist_ok=True)

        # Save file
        file_path = os.path.join(category_dir, unique_filename)
        file.save(file_path)

        # Create database record
        document = Document(
            filename=unique_filename,
            original_filename=filename,
            file_path=file_path,
            file_type=get_file_type(filename),
            category=category,
            description=description,
            uploaded_by=g.user.id,
            employee_id=int(employee_id) if employee_id else None,
            is_public=is_public
        )

        db.session.add(document)
        db.session.commit()

        log_audit_action('upload', 'document', document.id, f'Uploaded document: {filename} in category {category}')

        flash('Document uploaded successfully', 'success')
        return redirect(url_for('documents_list'))

    employees = Employee.query.filter(Employee.status == 'Active').order_by(Employee.full_name).all()
    return render_template('document_upload.html', employees=employees)

@app.route('/documents/<int:document_id>/download')
@login_required
def document_download(document_id):
    document = Document.query.get_or_404(document_id)

    # Check access permissions
    if g.user.role not in ['admin', 'hr'] and document.uploaded_by != g.user.id and not document.is_public:
        flash('Access denied', 'danger')
        return redirect(url_for('documents_list'))

    if not os.path.exists(document.file_path):
        flash('File not found', 'danger')
        return redirect(url_for('documents_list'))

    log_audit_action('download', 'document', document.id, f'Downloaded document: {document.original_filename}')

    return send_from_directory(
        os.path.dirname(document.file_path),
        os.path.basename(document.file_path),
        as_attachment=True,
        download_name=document.original_filename
    )

@app.route('/documents/<int:document_id>/delete', methods=['POST'])
@login_required
def document_delete(document_id):
    document = Document.query.get_or_404(document_id)

    # Check permissions
    if g.user.role not in ['admin', 'hr'] and document.uploaded_by != g.user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('documents_list'))

    # Delete file from filesystem
    if os.path.exists(document.file_path):
        os.remove(document.file_path)

    # Delete from database
    db.session.delete(document)
    db.session.commit()

    log_audit_action('delete', 'document', document_id, f'Deleted document: {document.original_filename}')

    flash('Document deleted successfully', 'success')
    return redirect(url_for('documents_list'))

# Advanced Reporting & Export Routes
@app.route('/reports/employees/pdf')
@login_required
@role_required('admin','hr')
def export_employees_pdf():
    """Export employees report as PDF"""
    employees = Employee.query.order_by(Employee.full_name).all()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
        alignment=1  # Center alignment
    )
    story.append(Paragraph("Employee Report", title_style))
    story.append(Spacer(1, 12))

    # Report info
    info_style = styles['Normal']
    story.append(Paragraph(f"Generated on: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}", info_style))
    story.append(Paragraph(f"Total Employees: {len(employees)}", info_style))
    story.append(Spacer(1, 20))

    # Table data
    data = [['Name', 'Email', 'Phone', 'Role', 'Region', 'Status', 'Employment Date']]

    for emp in employees:
        data.append([
            emp.full_name,
            emp.email,
            emp.phone,
            emp.role,
            emp.region,
            emp.status,
            emp.employment_date.strftime('%Y-%m-%d') if emp.employment_date else 'N/A'
        ])

    # Create table
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))

    story.append(table)
    doc.build(story)

    buffer.seek(0)
    log_audit_action('export', 'report', None, 'Exported employees report as PDF')

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'employees_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.pdf',
        mimetype='application/pdf'
    )

@app.route('/reports/employees/excel')
@login_required
@role_required('admin','hr')
def export_employees_excel():
    """Export employees report as Excel"""
    # Temporarily disabled - requires pandas installation
    flash('Excel export temporarily unavailable. Please use PDF export.', 'warning')
    return redirect(url_for('reports_list'))

@app.route('/reports/visits/pdf')
@login_required
def export_visits_pdf():
    """Export visits report as PDF"""
    # Get date range from request
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    query = Visit.query

    if start_date:
        start = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(Visit.planned_date >= start)

    if end_date:
        end = datetime.strptime(end_date, '%Y-%m-%d')
        query = query.filter(Visit.planned_date <= end)

    # Apply role-based filtering
    if g.user.role not in ['admin', 'supervisor']:
        query = query.filter(Visit.employee_id == g.user.id)

    visits = query.order_by(Visit.planned_date.desc()).all()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
        alignment=1
    )
    story.append(Paragraph("Visits Report", title_style))
    story.append(Spacer(1, 12))

    # Report info
    date_range = ""
    if start_date and end_date:
        date_range = f" ({start_date} to {end_date})"
    story.append(Paragraph(f"Generated on: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}{date_range}", styles['Normal']))
    story.append(Paragraph(f"Total Visits: {len(visits)}", styles['Normal']))
    story.append(Spacer(1, 20))

    # Table data
    data = [['Date', 'Employee', 'Client', 'Location', 'Outcome', 'Leads', 'Sales', 'Status']]

    for visit in visits:
        data.append([
            visit.planned_date.strftime('%Y-%m-%d'),
            visit.employee.full_name,
            visit.client_name,
            visit.client_location,
            visit.outcome.title(),
            str(visit.leads),
            f"${visit.sales_value:.2f}",
            'Completed' if visit.actual_checkout else 'Pending'
        ])

    # Create table
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))

    story.append(table)
    doc.build(story)

    buffer.seek(0)
    log_audit_action('export', 'report', None, 'Exported visits report as PDF')

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'visits_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.pdf',
        mimetype='application/pdf'
    )

@app.route('/reports/commission/pdf')
@login_required
@role_required('admin','hr','supervisor')
def export_commission_pdf():
    """Export commission report as PDF"""
    # Use same logic as commission calculator
    base_rate = float(request.args.get('base_rate', 0.05))
    bonus_threshold = float(request.args.get('bonus_threshold', 50000))
    bonus_rate = float(request.args.get('bonus_rate', 0.10))
    period = request.args.get('period', 'monthly')

    today = date.today()
    if period == 'monthly':
        start_date = today.replace(day=1)
        end_date = today
    elif period == 'quarterly':
        quarter = (today.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        start_date = date(today.year, start_month, 1)
        end_date = today
    else:
        start_date = date(today.year, 1, 1)
        end_date = today

    employees = Employee.query.filter(Employee.status == 'Active').all()
    commission_data = []

    for employee in employees:
        sales_query = db.session.query(
            db.func.sum(Visit.sales_value).label('total_sales'),
            db.func.count(Visit.id).label('visit_count')
        ).filter(
            Visit.employee_id == employee.id,
            Visit.actual_checkin >= start_date,
            Visit.actual_checkout <= end_date
        )

        result = sales_query.first()
        total_sales = result.total_sales or 0.0
        visit_count = result.visit_count or 0

        base_commission = total_sales * base_rate
        bonus_commission = 0.0

        if total_sales > bonus_threshold:
            bonus_sales = total_sales - bonus_threshold
            bonus_commission = bonus_sales * bonus_rate

        total_commission = base_commission + bonus_commission

        commission_data.append({
            'employee': employee,
            'total_sales': total_sales,
            'visit_count': visit_count,
            'base_commission': base_commission,
            'bonus_commission': bonus_commission,
            'total_commission': total_commission
        })

    commission_data.sort(key=lambda x: x['total_commission'], reverse=True)

    # Generate PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
        alignment=1
    )
    story.append(Paragraph("Commission Report", title_style))
    story.append(Spacer(1, 12))

    # Report info
    story.append(Paragraph(f"Period: {start_date.strftime('%B %d, %Y')} - {end_date.strftime('%B %d, %Y')}", styles['Normal']))
    story.append(Paragraph(f"Generated on: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
    story.append(Paragraph(f"Base Rate: {base_rate*100:.1f}% | Bonus Threshold: ${bonus_threshold:,.0f} | Bonus Rate: {bonus_rate*100:.1f}%", styles['Normal']))
    story.append(Spacer(1, 20))

    # Summary
    total_sales = sum(d['total_sales'] for d in commission_data)
    total_commissions = sum(d['total_commission'] for d in commission_data)
    story.append(Paragraph(f"Total Sales: ${total_sales:,.2f}", styles['Normal']))
    story.append(Paragraph(f"Total Commissions: ${total_commissions:,.2f}", styles['Normal']))
    story.append(Spacer(1, 20))

    # Table data
    data = [['Employee', 'Role', 'Visits', 'Sales', 'Base Commission', 'Bonus Commission', 'Total Commission']]

    for item in commission_data:
        data.append([
            item['employee'].full_name,
            item['employee'].role,
            str(item['visit_count']),
            f"${item['total_sales']:,.2f}",
            f"${item['base_commission']:,.2f}",
            f"${item['bonus_commission']:,.2f}",
            f"${item['total_commission']:,.2f}"
        ])

    # Create table
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))

    story.append(table)
    doc.build(story)

    buffer.seek(0)
    log_audit_action('export', 'report', None, 'Exported commission report as PDF')

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'commission_report_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.pdf',
        mimetype='application/pdf'
    )

# API Endpoints
@app.route('/api/visits', methods=['GET'])
@login_required
def api_visits():
    """API endpoint for visit data"""
    visits = Visit.query.filter(Visit.actual_checkin.isnot(None)).order_by(Visit.actual_checkin.desc()).limit(100).all()
    visit_data = []
    for visit in visits:
        visit_data.append({
            'id': visit.id,
            'employee': visit.employee.full_name,
            'client': visit.client_name,
            'location': visit.client_location,
            'checkin': visit.actual_checkin.isoformat() if visit.actual_checkin else None,
            'checkout': visit.actual_checkout.isoformat() if visit.actual_checkout else None,
            'outcome': visit.outcome,
            'leads': visit.leads,
            'sales': visit.sales_value
        })
    return {'visits': visit_data}

@app.route('/api/employees', methods=['GET'])
@login_required
def api_employees():
    """API endpoint for employee data"""
    employees = Employee.query.filter(Employee.status == 'Active').all()
    employee_data = []
    for emp in employees:
        employee_data.append({
            'id': emp.id,
            'name': emp.full_name,
            'email': emp.email,
            'role': emp.role,
            'region': emp.region,
            'status': emp.status
        })
    return {'employees': employee_data}

@app.route('/api/reports', methods=['GET'])
@login_required
def api_reports():
    """API endpoint for report data"""
    reports = Report.query.order_by(Report.date.desc()).limit(100).all()
    report_data = []
    for report in reports:
        report_data.append({
            'id': report.id,
            'employee': report.employee.full_name,
            'date': report.date.isoformat(),
            'area': report.area,
            'businesses_visited': report.businesses_visited,
            'leads_generated': report.leads_generated,
            'meetings_booked': report.meetings_booked
        })
    return {'reports': report_data}

@app.route('/commissions')
@login_required
@role_required('admin','hr','supervisor')
def commissions_calculator():
    # Get commission parameters from request or use defaults
    base_rate = float(request.args.get('base_rate', 0.05))  # 5% base commission
    bonus_threshold = float(request.args.get('bonus_threshold', 50000))  # $50k threshold
    bonus_rate = float(request.args.get('bonus_rate', 0.10))  # 10% bonus rate
    period = request.args.get('period', 'monthly')  # monthly, quarterly, yearly

    # Calculate date range
    today = date.today()
    if period == 'monthly':
        start_date = today.replace(day=1)
        end_date = today
    elif period == 'quarterly':
        quarter = (today.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        start_date = date(today.year, start_month, 1)
        end_date = today
    else:  # yearly
        start_date = date(today.year, 1, 1)
        end_date = today

    # Calculate commissions for each employee
    employees = Employee.query.filter(Employee.status == 'Active').all()
    commission_data = []

    for employee in employees:
        # Get sales data for the period
        sales_query = db.session.query(
            db.func.sum(Visit.sales_value).label('total_sales'),
            db.func.count(Visit.id).label('visit_count')
        ).filter(
            Visit.employee_id == employee.id,
            Visit.actual_checkin >= start_date,
            Visit.actual_checkout <= end_date
        )

        result = sales_query.first()
        total_sales = result.total_sales or 0.0
        visit_count = result.visit_count or 0

        # Calculate commission
        base_commission = total_sales * base_rate
        bonus_commission = 0.0

        if total_sales > bonus_threshold:
            bonus_sales = total_sales - bonus_threshold
            bonus_commission = bonus_sales * bonus_rate

        total_commission = base_commission + bonus_commission

        commission_data.append({
            'employee': employee,
            'total_sales': total_sales,
            'visit_count': visit_count,
            'base_commission': base_commission,
            'bonus_commission': bonus_commission,
            'total_commission': total_commission
        })

    # Sort by total commission descending
    commission_data.sort(key=lambda x: x['total_commission'], reverse=True)

    return render_template('commissions.html',
                         commission_data=commission_data,
                         period=period,
                         start_date=start_date,
                         end_date=end_date,
                         base_rate=base_rate,
                         bonus_threshold=bonus_threshold,
                         bonus_rate=bonus_rate)

# GPS Tracking Routes
@app.route('/api/gps/update', methods=['POST'])
@login_required
def gps_update():
    """API endpoint for GPS location updates from mobile devices"""
    data = request.get_json()

    if not data:
        return {'error': 'No data provided'}, 400

    employee_id = data.get('employee_id')
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    timestamp = data.get('timestamp')

    if not all([employee_id, latitude, longitude]):
        return {'error': 'Missing required fields'}, 400

    # Verify employee exists and is active
    employee = Employee.query.get(employee_id)
    if not employee or employee.status != 'Active':
        return {'error': 'Invalid employee'}, 403

    # Create or update GPS location record
    # For now, we'll store this in a simple way - in production you'd want a dedicated GPS table
    # Let's add this to the visit if they're currently on a visit
    current_visit = Visit.query.filter(
        Visit.employee_id == employee_id,
        Visit.actual_checkout.is_(None),
        Visit.actual_checkin.isnot(None)
    ).first()

    if current_visit:
        # Update current visit with GPS data
        current_visit.client_lat = latitude
        current_visit.client_lng = longitude
        db.session.commit()

        # Check geo-fence
        alert = verify_visit(current_visit)
        if alert:
            # Create alert
            new_alert = Alert(
                type='geo_fence',
                severity='high',
                title='Geo-fence Violation',
                message=f'Employee {employee.full_name} is outside assigned area during visit to {current_visit.client_name}',
                employee_id=employee_id,
                visit_id=current_visit.id,
                area_id=current_visit.area_id
            )
            db.session.add(new_alert)
            db.session.commit()

    return {'status': 'success', 'message': 'GPS location updated'}

@app.route('/api/employee/<int:employee_id>/location')
@login_required
def get_employee_location(employee_id):
    """Get last known location of an employee"""
    # Check permissions
    if g.user.role not in ['admin', 'supervisor'] and g.user.id != employee_id:
        return {'error': 'Unauthorized'}, 403

    # Get most recent visit with GPS data
    recent_visit = Visit.query.filter(
        Visit.employee_id == employee_id,
        Visit.client_lat.isnot(None),
        Visit.client_lng.isnot(None)
    ).order_by(Visit.actual_checkin.desc()).first()

    if recent_visit:
        return {
            'latitude': recent_visit.client_lat,
            'longitude': recent_visit.client_lng,
            'timestamp': recent_visit.actual_checkin.isoformat() if recent_visit.actual_checkin else None,
            'client': recent_visit.client_name,
            'status': 'on_visit' if not recent_visit.actual_checkout else 'last_visit'
        }

    return {'error': 'No location data available'}, 404

@app.route('/audit-logs')
@login_required
@role_required('admin')
def audit_logs():
    # Check if export requested
    if request.args.get('export') == 'csv':
        return export_audit_logs_csv()

    page = request.args.get('page', 1, type=int)
    per_page = 50

    query = AuditLog.query

    # Filter by action
    action_filter = request.args.get('action', '')
    if action_filter:
        query = query.filter(AuditLog.action == action_filter)

    # Filter by resource type
    resource_filter = request.args.get('resource_type', '')
    if resource_filter:
        query = query.filter(AuditLog.resource_type == resource_filter)

    # Filter by date range
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if start_date:
        start = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(AuditLog.created_at >= start)

    if end_date:
        end = datetime.strptime(end_date, '%Y-%m-%d')
        end = end.replace(hour=23, minute=59, second=59)
        query = query.filter(AuditLog.created_at <= end)

    audit_logs = query.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    # Get filter options
    actions = db.session.query(AuditLog.action).distinct().order_by(AuditLog.action).all()
    actions = [a[0] for a in actions]

    resource_types = db.session.query(AuditLog.resource_type).distinct().order_by(AuditLog.resource_type).all()
    resource_types = [r[0] for r in resource_types]

    return render_template('audit_logs.html',
                         audit_logs=audit_logs,
                         actions=actions,
                         resource_types=resource_types)

def export_audit_logs_csv():
    """Export audit logs as CSV"""
    import csv
    from io import StringIO

    query = AuditLog.query

    # Apply same filters as the main view
    action_filter = request.args.get('action', '')
    if action_filter:
        query = query.filter(AuditLog.action == action_filter)

    resource_filter = request.args.get('resource_type', '')
    if resource_filter:
        query = query.filter(AuditLog.resource_type == resource_filter)

    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if start_date:
        start = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(AuditLog.created_at >= start)

    if end_date:
        end = datetime.strptime(end_date, '%Y-%m-%d')
        end = end.replace(hour=23, minute=59, second=59)
        query = query.filter(AuditLog.created_at <= end)

    logs = query.order_by(AuditLog.created_at.desc()).all()

    # Create CSV
    output = StringIO()
    writer = csv.writer(output)

    # Write header
    writer.writerow(['Timestamp', 'User', 'User Role', 'Action', 'Resource Type', 'Resource ID', 'Description', 'IP Address'])

    # Write data
    for log in logs:
        writer.writerow([
            log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            log.user.username if log.user else 'System',
            log.user.role if log.user else 'N/A',
            log.action,
            log.resource_type,
            log.resource_id or '',
            log.description,
            log.ip_address or ''
        ])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=audit_logs.csv'}
    )

# Calendar Integration Routes
@app.route('/calendar/settings')
@login_required
def calendar_settings():
    """Calendar integration settings page"""
    settings = CalendarSettings.query.filter_by(employee_id=g.user.id).first()
    return render_template('calendar_settings.html', settings=settings)

@app.route('/calendar/settings/update', methods=['POST'])
@login_required
def calendar_settings_update():
    """Update calendar settings"""
    settings = CalendarSettings.query.filter_by(employee_id=g.user.id).first()
    if not settings:
        settings = CalendarSettings(employee_id=g.user.id)
        db.session.add(settings)

    settings.google_calendar_id = request.form.get('google_calendar_id')
    settings.sync_enabled = 'sync_enabled' in request.form

    db.session.commit()
    log_audit_action('update', 'calendar_settings', settings.id, 'Updated calendar settings')

    flash('Calendar settings updated successfully', 'success')
    return redirect(url_for('calendar_settings'))

@app.route('/calendar/sync')
@login_required
def calendar_sync():
    """Sync calendar events"""
    # This would integrate with Google Calendar API
    # For now, just mark as synced
    settings = CalendarSettings.query.filter_by(employee_id=g.user.id).first()
    if settings and settings.sync_enabled:
        settings.last_sync = datetime.utcnow()
        db.session.commit()
        flash('Calendar synced successfully', 'success')
    else:
        flash('Calendar sync is not enabled', 'warning')

    return redirect(url_for('calendar_view'))

@app.route('/calendar/view')
@login_required
def calendar_view():
    """Calendar view with events"""
    # Get events for current user
    events = CalendarEvent.query.filter_by(employee_id=g.user.id).all()

    # Also get meetings and visits as calendar events
    meetings = Meeting.query.filter_by(assigned_staff_id=g.user.id).all()
    visits = Visit.query.filter_by(employee_id=g.user.id).all()

    calendar_events = []

    # Add calendar events
    for event in events:
        calendar_events.append({
            'id': event.id,
            'title': event.title,
            'start': event.start_time.isoformat(),
            'end': event.end_time.isoformat(),
            'type': 'calendar',
            'color': '#3788d8'
        })

    # Add meetings
    for meeting in meetings:
        calendar_events.append({
            'id': meeting.id,
            'title': f"Meeting: {meeting.client_name}",
            'start': meeting.date_time.isoformat(),
            'end': (meeting.date_time + timedelta(hours=1)).isoformat(),
            'type': 'meeting',
            'color': '#28a745'
        })

    # Add visits
    for visit in visits:
        calendar_events.append({
            'id': visit.id,
            'title': f"Visit: {visit.client_name}",
            'start': visit.planned_date.isoformat() + 'T09:00:00',
            'end': visit.planned_date.isoformat() + 'T17:00:00',
            'type': 'visit',
            'color': '#ffc107'
        })

    return render_template('calendar_view.html', events=calendar_events)

@app.route('/calendar/event/add', methods=['GET', 'POST'])
@login_required
def calendar_event_add():
    """Add a calendar event"""
    if request.method == 'POST':
        event = CalendarEvent(
            employee_id=g.user.id,
            title=request.form['title'],
            description=request.form.get('description'),
            start_time=datetime.fromisoformat(request.form['start_time']),
            end_time=datetime.fromisoformat(request.form['end_time']),
            location=request.form.get('location'),
            event_type=request.form.get('event_type', 'personal')
        )
        db.session.add(event)
        db.session.commit()

        log_audit_action('create', 'calendar_event', event.id, f'Created calendar event: {event.title}')
        flash('Calendar event created successfully', 'success')
        return redirect(url_for('calendar_view'))

    return render_template('calendar_event_form.html')

@app.route('/calendar/event/<int:event_id>/edit', methods=['GET', 'POST'])
@login_required
def calendar_event_edit(event_id):
    """Edit a calendar event"""
    event = CalendarEvent.query.get_or_404(event_id)
    if event.employee_id != g.user.id and g.user.role not in ['admin', 'hr']:
        flash('Access denied', 'danger')
        return redirect(url_for('calendar_view'))

    if request.method == 'POST':
        event.title = request.form['title']
        event.description = request.form.get('description')
        event.start_time = datetime.fromisoformat(request.form['start_time'])
        event.end_time = datetime.fromisoformat(request.form['end_time'])
        event.location = request.form.get('location')
        event.event_type = request.form.get('event_type', 'personal')

        db.session.commit()
        log_audit_action('update', 'calendar_event', event.id, f'Updated calendar event: {event.title}')
        flash('Calendar event updated successfully', 'success')
        return redirect(url_for('calendar_view'))

    return render_template('calendar_event_form.html', event=event)

@app.route('/calendar/event/<int:event_id>/delete', methods=['POST'])
@login_required
def calendar_event_delete(event_id):
    """Delete a calendar event"""
    event = CalendarEvent.query.get_or_404(event_id)
    if event.employee_id != g.user.id and g.user.role not in ['admin', 'hr']:
        flash('Access denied', 'danger')
        return redirect(url_for('calendar_view'))

    db.session.delete(event)
    db.session.commit()
    log_audit_action('delete', 'calendar_event', event_id, f'Deleted calendar event: {event.title}')
    flash('Calendar event deleted successfully', 'success')
    return redirect(url_for('calendar_view'))

# Performance Management Routes
@app.route('/performance/goals')
@login_required
def performance_goals():
    """Performance goals management page"""
    if g.user.role == 'admin':
        goals = PerformanceGoal.query.order_by(PerformanceGoal.created_at.desc()).all()
    elif g.user.role == 'hr':
        goals = PerformanceGoal.query.order_by(PerformanceGoal.created_at.desc()).all()
    else:
        goals = PerformanceGoal.query.filter_by(employee_id=g.user.id).order_by(PerformanceGoal.created_at.desc()).all()

    return render_template('performance_goals.html', goals=goals)

@app.route('/performance/goals/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr','supervisor')
def performance_goal_add():
    """Add a new performance goal"""
    if request.method == 'POST':
        goal = PerformanceGoal(
            employee_id=request.form['employee_id'],
            title=request.form['title'],
            description=request.form.get('description'),
            category=request.form.get('category'),
            target_value=float(request.form.get('target_value', 0)),
            unit=request.form.get('unit'),
            start_date=datetime.strptime(request.form['start_date'], '%Y-%m-%d').date(),
            end_date=datetime.strptime(request.form['end_date'], '%Y-%m-%d').date(),
            priority=request.form.get('priority', 'medium'),
            created_by=g.user.id
        )
        db.session.add(goal)
        db.session.commit()

        log_audit_action('create', 'performance_goal', goal.id, f'Created goal: {goal.title}')
        flash('Performance goal created successfully', 'success')
        return redirect(url_for('performance_goals'))

    employees = Employee.query.filter(Employee.status == 'Active').order_by(Employee.full_name).all()
    return render_template('performance_goal_form.html', employees=employees)

@app.route('/performance/goals/<int:goal_id>/edit', methods=['GET', 'POST'])
@login_required
def performance_goal_edit(goal_id):
    """Edit a performance goal"""
    goal = PerformanceGoal.query.get_or_404(goal_id)

    # Check permissions
    if g.user.role not in ['admin', 'hr'] and goal.employee_id != g.user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('performance_goals'))

    if request.method == 'POST':
        goal.title = request.form['title']
        goal.description = request.form.get('description')
        goal.category = request.form.get('category')
        goal.target_value = float(request.form.get('target_value', 0))
        goal.current_value = float(request.form.get('current_value', 0))
        goal.unit = request.form.get('unit')
        goal.start_date = datetime.strptime(request.form['start_date'], '%Y-%m-%d').date()
        goal.end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()
        goal.priority = request.form.get('priority', 'medium')
        goal.status = request.form.get('status', 'active')

        db.session.commit()
        log_audit_action('update', 'performance_goal', goal.id, f'Updated goal: {goal.title}')
        flash('Performance goal updated successfully', 'success')
        return redirect(url_for('performance_goals'))

    return render_template('performance_goal_form.html', goal=goal)

@app.route('/performance/goals/<int:goal_id>/delete', methods=['POST'])
@login_required
@role_required('admin','hr')
def performance_goal_delete(goal_id):
    """Delete a performance goal"""
    goal = PerformanceGoal.query.get_or_404(goal_id)
    db.session.delete(goal)
    db.session.commit()

    log_audit_action('delete', 'performance_goal', goal_id, f'Deleted goal: {goal.title}')
    flash('Performance goal deleted successfully', 'success')
    return redirect(url_for('performance_goals'))

@app.route('/performance/reviews')
@login_required
def performance_reviews():
    """Performance reviews management page"""
    if g.user.role == 'admin':
        reviews = PerformanceReview.query.order_by(PerformanceReview.created_at.desc()).all()
    elif g.user.role == 'hr':
        reviews = PerformanceReview.query.order_by(PerformanceReview.created_at.desc()).all()
    else:
        # Employees can see their own reviews, managers can see reviews they conducted
        reviews = PerformanceReview.query.filter(
            (PerformanceReview.employee_id == g.user.id) | (PerformanceReview.reviewer_id == g.user.id)
        ).order_by(PerformanceReview.created_at.desc()).all()

    return render_template('performance_reviews.html', reviews=reviews)

@app.route('/performance/reviews/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr','supervisor')
def performance_review_add():
    """Add a new performance review"""
    if request.method == 'POST':
        review = PerformanceReview(
            employee_id=request.form['employee_id'],
            reviewer_id=g.user.id,
            review_type=request.form['review_type'],
            review_period_start=datetime.strptime(request.form['period_start'], '%Y-%m-%d').date(),
            review_period_end=datetime.strptime(request.form['period_end'], '%Y-%m-%d').date(),
            overall_rating=float(request.form.get('overall_rating', 0)),
            strengths=request.form.get('strengths'),
            areas_for_improvement=request.form.get('areas_for_improvement'),
            goals_achieved=request.form.get('goals_achieved'),
            development_plan=request.form.get('development_plan'),
            reviewer_comments=request.form.get('reviewer_comments'),
            status='draft'
        )
        db.session.add(review)
        db.session.commit()

        log_audit_action('create', 'performance_review', review.id, f'Created review for employee {review.employee.full_name}')
        flash('Performance review created successfully', 'success')
        return redirect(url_for('performance_reviews'))

    employees = Employee.query.filter(Employee.status == 'Active').order_by(Employee.full_name).all()
    return render_template('performance_review_form.html', employees=employees)

@app.route('/performance/reviews/<int:review_id>/edit', methods=['GET', 'POST'])
@login_required
def performance_review_edit(review_id):
    """Edit a performance review"""
    review = PerformanceReview.query.get_or_404(review_id)

    # Check permissions
    if g.user.role not in ['admin', 'hr'] and review.reviewer_id != g.user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('performance_reviews'))

    if request.method == 'POST':
        review.review_type = request.form['review_type']
        review.review_period_start = datetime.strptime(request.form['period_start'], '%Y-%m-%d').date()
        review.review_period_end = datetime.strptime(request.form['period_end'], '%Y-%m-%d').date()
        review.overall_rating = float(request.form.get('overall_rating', 0))
        review.strengths = request.form.get('strengths')
        review.areas_for_improvement = request.form.get('areas_for_improvement')
        review.goals_achieved = request.form.get('goals_achieved')
        review.development_plan = request.form.get('development_plan')
        review.reviewer_comments = request.form.get('reviewer_comments')
        review.employee_comments = request.form.get('employee_comments')
        review.status = request.form.get('status', 'draft')

        if review.status == 'submitted' and not review.submitted_at:
            review.submitted_at = datetime.utcnow()
        elif review.status == 'reviewed' and not review.reviewed_at:
            review.reviewed_at = datetime.utcnow()

        db.session.commit()
        log_audit_action('update', 'performance_review', review.id, f'Updated review for employee {review.employee.full_name}')
        flash('Performance review updated successfully', 'success')
        return redirect(url_for('performance_reviews'))

    return render_template('performance_review_form.html', review=review)

@app.route('/performance/feedback')
@login_required
def performance_feedback():
    """360-degree feedback management"""
    if g.user.role == 'admin':
        feedback = Feedback360.query.order_by(Feedback360.created_at.desc()).all()
    else:
        # Users can see feedback they've given and received
        feedback = Feedback360.query.filter(
            (Feedback360.employee_id == g.user.id) | (Feedback360.reviewer_id == g.user.id)
        ).order_by(Feedback360.created_at.desc()).all()

    return render_template('performance_feedback.html', feedback=feedback)

@app.route('/performance/feedback/give/<int:employee_id>', methods=['GET', 'POST'])
@login_required
def performance_feedback_give(employee_id):
    """Give 360-degree feedback"""
    employee = Employee.query.get_or_404(employee_id)

    if request.method == 'POST':
        feedback = Feedback360(
            employee_id=employee_id,
            reviewer_id=g.user.id,
            relationship_type=request.form['relationship_type'],
            communication_rating=int(request.form.get('communication_rating', 0)),
            teamwork_rating=int(request.form.get('teamwork_rating', 0)),
            leadership_rating=int(request.form.get('leadership_rating', 0)),
            technical_skills_rating=int(request.form.get('technical_skills_rating', 0)),
            strengths=request.form.get('strengths'),
            areas_for_improvement=request.form.get('areas_for_improvement'),
            comments=request.form.get('comments'),
            is_anonymous=request.form.get('is_anonymous') == 'on',
            status='submitted',
            submitted_at=datetime.utcnow()
        )
        db.session.add(feedback)
        db.session.commit()

        log_audit_action('create', 'feedback_360', feedback.id, f'Provided feedback for {employee.full_name}')
        flash('Feedback submitted successfully', 'success')
        return redirect(url_for('performance_feedback'))

    return render_template('performance_feedback_form.html', employee=employee)

# Expense Management Routes (UI completion)
@app.route('/expenses')
@login_required
def expenses_list():
    """List all expenses"""
    if g.user.role == 'admin':
        expenses = Expense.query.order_by(Expense.created_at.desc()).all()
    elif g.user.role == 'hr':
        expenses = Expense.query.order_by(Expense.created_at.desc()).all()
    else:
        expenses = Expense.query.filter_by(employee_id=g.user.id).order_by(Expense.created_at.desc()).all()

    return render_template('expenses.html', expenses=expenses)

@app.route('/expenses/add', methods=['GET', 'POST'])
@login_required
def expense_add():
    """Add a new expense"""
    if request.method == 'POST':
        expense = Expense(
            employee_id=g.user.id,
            category=request.form['category'],
            description=request.form['description'],
            amount=float(request.form['amount']),
            currency=request.form.get('currency', 'USD'),
            expense_date=datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date()
        )

        # Handle receipt upload
        if 'receipt' in request.files:
            file = request.files['receipt']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_path = os.path.join(UPLOAD_FOLDER, 'expenses', filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                file.save(file_path)
                expense.receipt_path = f'expenses/{filename}'

        db.session.add(expense)
        db.session.commit()

        log_audit_action('create', 'expense', expense.id, f'Created expense: {expense.description}')
        flash('Expense submitted successfully', 'success')
        return redirect(url_for('expenses_list'))

    return render_template('expense_form.html')

@app.route('/expenses/<int:expense_id>/edit', methods=['GET', 'POST'])
@login_required
def expense_edit(expense_id):
    """Edit an expense"""
    expense = Expense.query.get_or_404(expense_id)

    # Check permissions
    if g.user.role not in ['admin', 'hr'] and expense.employee_id != g.user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('expenses_list'))

    if request.method == 'POST':
        expense.category = request.form['category']
        expense.description = request.form['description']
        expense.amount = float(request.form['amount'])
        expense.currency = request.form.get('currency', 'USD')
        expense.expense_date = datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date()

        # Handle receipt upload
        if 'receipt' in request.files:
            file = request.files['receipt']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_path = os.path.join(UPLOAD_FOLDER, 'expenses', filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                file.save(file_path)
                expense.receipt_path = f'expenses/{filename}'

        db.session.commit()
        log_audit_action('update', 'expense', expense.id, f'Updated expense: {expense.description}')
        flash('Expense updated successfully', 'success')
        return redirect(url_for('expenses_list'))

    return render_template('expense_form.html', expense=expense)

@app.route('/expenses/<int:expense_id>/approve', methods=['POST'])
@login_required
@role_required('admin','hr','supervisor')
def expense_approve(expense_id):
    """Approve an expense"""
    expense = Expense.query.get_or_404(expense_id)
    expense.status = 'approved'
    expense.approved_by = g.user.id
    expense.approved_at = datetime.utcnow()

    db.session.commit()
    log_audit_action('approve', 'expense', expense.id, f'Approved expense: {expense.description}')
    flash('Expense approved successfully', 'success')
    return redirect(url_for('expenses_list'))

@app.route('/expenses/<int:expense_id>/reject', methods=['POST'])
@login_required
@role_required('admin','hr','supervisor')
def expense_reject(expense_id):
    """Reject an expense"""
    expense = Expense.query.get_or_404(expense_id)
    expense.status = 'rejected'
    expense.approved_by = g.user.id
    expense.approved_at = datetime.utcnow()

    db.session.commit()
    log_audit_action('reject', 'expense', expense.id, f'Rejected expense: {expense.description}')
    flash('Expense rejected', 'warning')
    return redirect(url_for('expenses_list'))

# Time Tracking Routes
@app.route('/time-tracking')
@login_required
def time_tracking():
    """Time tracking dashboard"""
    if g.user.role == 'admin':
        time_entries = TimeEntry.query.order_by(TimeEntry.start_time.desc()).limit(100).all()
        projects = Project.query.filter_by(status='active').all()
    elif g.user.role == 'hr':
        time_entries = TimeEntry.query.order_by(TimeEntry.start_time.desc()).limit(100).all()
        projects = Project.query.filter_by(status='active').all()
    else:
        time_entries = TimeEntry.query.filter_by(employee_id=g.user.id).order_by(TimeEntry.start_time.desc()).limit(50).all()
        projects = Project.query.filter(
            (Project.manager_id == g.user.id) | (Project.status == 'active')
        ).all()

    return render_template('time_tracking.html', time_entries=time_entries, projects=projects)

@app.route('/time-tracking/start', methods=['POST'])
@login_required
def time_tracking_start():
    """Start a time tracking session"""
    # Stop any currently active entries for this user
    active_entries = TimeEntry.query.filter_by(employee_id=g.user.id, status='active').all()
    for entry in active_entries:
        entry.status = 'completed'
        entry.end_time = datetime.utcnow()
        entry.duration_hours = (entry.end_time - entry.start_time).total_seconds() / 3600

    # Create new time entry
    entry = TimeEntry(
        employee_id=g.user.id,
        project_id=request.form.get('project_id'),
        task_description=request.form['task_description'],
        start_time=datetime.utcnow(),
        category=request.form.get('category', 'work'),
        billable=request.form.get('billable') == 'on'
    )
    db.session.add(entry)
    db.session.commit()

    log_audit_action('start', 'time_entry', entry.id, f'Started tracking: {entry.task_description}')
    flash('Time tracking started', 'success')
    return redirect(url_for('time_tracking'))

@app.route('/time-tracking/stop/<int:entry_id>', methods=['POST'])
@login_required
def time_tracking_stop(entry_id):
    """Stop a time tracking session"""
    entry = TimeEntry.query.get_or_404(entry_id)

    if entry.employee_id != g.user.id and g.user.role not in ['admin', 'hr']:
        flash('Access denied', 'danger')
        return redirect(url_for('time_tracking'))

    entry.status = 'completed'
    entry.end_time = datetime.utcnow()
    entry.duration_hours = (entry.end_time - entry.start_time).total_seconds() / 3600

    db.session.commit()
    log_audit_action('stop', 'time_entry', entry.id, f'Stopped tracking: {entry.task_description}')
    flash('Time tracking stopped', 'success')
    return redirect(url_for('time_tracking'))

@app.route('/projects')
@login_required
def projects_list():
    """List all projects"""
    if g.user.role == 'admin':
        projects = Project.query.order_by(Project.created_at.desc()).all()
    else:
        projects = Project.query.filter(
            (Project.manager_id == g.user.id) | (Project.status == 'active')
        ).order_by(Project.created_at.desc()).all()

    return render_template('projects.html', projects=projects)

@app.route('/projects/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr','supervisor')
def project_add():
    """Add a new project"""
    if request.method == 'POST':
        project = Project(
            name=request.form['name'],
            description=request.form.get('description'),
            client_name=request.form.get('client_name'),
            start_date=datetime.strptime(request.form['start_date'], '%Y-%m-%d').date() if request.form.get('start_date') else None,
            end_date=datetime.strptime(request.form['end_date'], '%Y-%m-%d').date() if request.form.get('end_date') else None,
            budget=float(request.form.get('budget', 0)),
            manager_id=request.form.get('manager_id')
        )
        db.session.add(project)
        db.session.commit()

        log_audit_action('create', 'project', project.id, f'Created project: {project.name}')
        flash('Project created successfully', 'success')
        return redirect(url_for('projects_list'))

    managers = User.query.filter(User.role.in_(['admin', 'hr', 'supervisor'])).order_by(User.username).all()
    return render_template('project_form.html', managers=managers)

@app.route('/projects/<int:project_id>/edit', methods=['GET', 'POST'])
@login_required
def project_edit(project_id):
    """Edit a project"""
    project = Project.query.get_or_404(project_id)

    # Check permissions
    if g.user.role not in ['admin', 'hr'] and project.manager_id != g.user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('projects_list'))

    if request.method == 'POST':
        project.name = request.form['name']
        project.description = request.form.get('description')
        project.client_name = request.form.get('client_name')
        project.start_date = datetime.strptime(request.form['start_date'], '%Y-%m-%d').date() if request.form.get('start_date') else None
        project.end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date() if request.form.get('end_date') else None
        project.budget = float(request.form.get('budget', 0))
        project.status = request.form.get('status', 'active')
        project.manager_id = request.form.get('manager_id')

        db.session.commit()
        log_audit_action('update', 'project', project.id, f'Updated project: {project.name}')
        flash('Project updated successfully', 'success')
        return redirect(url_for('projects_list'))

    return render_template('project_form.html', project=project, managers=managers)

# Recruitment Module Routes
@app.route('/recruitment/jobs')
@login_required
def job_postings():
    """Job postings management"""
    if g.user.role == 'admin':
        jobs = JobPosting.query.order_by(JobPosting.created_at.desc()).all()
    elif g.user.role == 'hr':
        jobs = JobPosting.query.order_by(JobPosting.created_at.desc()).all()
    else:
        jobs = JobPosting.query.filter_by(status='published').order_by(JobPosting.created_at.desc()).all()

    return render_template('job_postings.html', jobs=jobs)

@app.route('/recruitment/jobs/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def job_posting_add():
    """Add a new job posting"""
    if request.method == 'POST':
        job = JobPosting(
            title=request.form['title'],
            department=request.form['department'],
            location=request.form.get('location'),
            employment_type=request.form['employment_type'],
            description=request.form['description'],
            requirements=request.form.get('requirements'),
            salary_min=float(request.form.get('salary_min', 0)),
            salary_max=float(request.form.get('salary_max', 0)),
            application_deadline=datetime.strptime(request.form['application_deadline'], '%Y-%m-%d').date() if request.form.get('application_deadline') else None,
            posted_by=g.user.id,
            status='draft'
        )
        db.session.add(job)
        db.session.commit()

        log_audit_action('create', 'job_posting', job.id, f'Created job posting: {job.title}')
        flash('Job posting created successfully', 'success')
        return redirect(url_for('job_postings'))

    return render_template('job_posting_form.html')

@app.route('/recruitment/jobs/<int:job_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def job_posting_edit(job_id):
    """Edit a job posting"""
    job = JobPosting.query.get_or_404(job_id)

    if request.method == 'POST':
        job.title = request.form['title']
        job.department = request.form['department']
        job.location = request.form.get('location')
        job.employment_type = request.form['employment_type']
        job.description = request.form['description']
        job.requirements = request.form.get('requirements')
        job.salary_min = float(request.form.get('salary_min', 0))
        job.salary_max = float(request.form.get('salary_max', 0))
        job.application_deadline = datetime.strptime(request.form['application_deadline'], '%Y-%m-%d').date() if request.form.get('application_deadline') else None
        job.status = request.form.get('status', 'draft')

        db.session.commit()
        log_audit_action('update', 'job_posting', job.id, f'Updated job posting: {job.title}')
        flash('Job posting updated successfully', 'success')
        return redirect(url_for('job_postings'))

    return render_template('job_posting_form.html', job=job)

@app.route('/recruitment/applications')
@login_required
def job_applications():
    """Job applications management"""
    if g.user.role == 'admin':
        applications = JobApplication.query.order_by(JobApplication.applied_at.desc()).all()
    elif g.user.role == 'hr':
        applications = JobApplication.query.order_by(JobApplication.applied_at.desc()).all()
    else:
        applications = JobApplication.query.filter_by(applicant_id=g.user.id).order_by(JobApplication.applied_at.desc()).all()

    return render_template('job_applications.html', applications=applications)

@app.route('/recruitment/jobs/<int:job_id>/apply', methods=['GET', 'POST'])
@login_required
def job_apply(job_id):
    """Apply for a job"""
    job = JobPosting.query.get_or_404(job_id)

    if request.method == 'POST':
        application = JobApplication(
            job_id=job_id,
            applicant_id=g.user.id,
            cover_letter=request.form.get('cover_letter'),
            expected_salary=float(request.form.get('expected_salary', 0)),
            availability_date=datetime.strptime(request.form['availability_date'], '%Y-%m-%d').date() if request.form.get('availability_date') else None,
            status='submitted'
        )

        # Handle resume upload
        if 'resume' in request.files:
            file = request.files['resume']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_path = os.path.join(UPLOAD_FOLDER, 'resumes', filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                file.save(file_path)
                application.resume_path = f'resumes/{filename}'

        db.session.add(application)
        db.session.commit()

        log_audit_action('create', 'job_application', application.id, f'Applied for job: {job.title}')
        flash('Application submitted successfully', 'success')
        return redirect(url_for('job_applications'))

    return render_template('job_application_form.html', job=job)

@app.route('/recruitment/applications/<int:app_id>/status', methods=['POST'])
@login_required
@role_required('admin','hr')
def job_application_status(app_id):
    """Update job application status"""
    application = JobApplication.query.get_or_404(app_id)
    new_status = request.form['status']

    application.status = new_status
    if new_status == 'interviewed':
        application.interviewed_at = datetime.utcnow()
    elif new_status == 'hired':
        application.hired_at = datetime.utcnow()
    elif new_status == 'rejected':
        application.rejected_at = datetime.utcnow()

    db.session.commit()
    log_audit_action('update', 'job_application', app_id, f'Updated application status to {new_status}')
    flash('Application status updated', 'success')
    return redirect(url_for('job_applications'))

@app.route('/recruitment/interviews')
@login_required
def interviews():
    """Interview management"""
    if g.user.role == 'admin':
        interviews_list = Interview.query.order_by(Interview.scheduled_at.desc()).all()
    elif g.user.role == 'hr':
        interviews_list = Interview.query.order_by(Interview.scheduled_at.desc()).all()
    else:
        interviews_list = Interview.query.filter(
            (Interview.candidate_id == g.user.id) | (Interview.interviewer_id == g.user.id)
        ).order_by(Interview.scheduled_at.desc()).all()

    return render_template('interviews.html', interviews=interviews_list)

@app.route('/recruitment/interviews/schedule/<int:app_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def interview_schedule(app_id):
    """Schedule an interview"""
    application = JobApplication.query.get_or_404(app_id)

    if request.method == 'POST':
        interview = Interview(
            application_id=app_id,
            interviewer_id=request.form['interviewer_id'],
            scheduled_at=datetime.fromisoformat(request.form['scheduled_at']),
            interview_type=request.form['interview_type'],
            location=request.form.get('location'),
            notes=request.form.get('notes'),
            status='scheduled'
        )
        db.session.add(interview)
        db.session.commit()

        log_audit_action('create', 'interview', interview.id, f'Scheduled interview for {application.applicant.username}')
        flash('Interview scheduled successfully', 'success')
        return redirect(url_for('interviews'))

    interviewers = User.query.filter(User.role.in_(['admin', 'hr', 'supervisor'])).order_by(User.username).all()
    return render_template('interview_form.html', application=application, interviewers=interviewers)

# Mobile API Routes
@app.route('/api/v1/login', methods=['POST'])
def api_login():
    """API login endpoint"""
    data = request.get_json()
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'error': 'Username and password required'}), 400

    user = User.query.filter_by(username=data['username']).first()
    if user and user.check_password(data['password']):
        token = user.generate_api_token()
        return jsonify({
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role
            }
        })
    return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/api/v1/employees', methods=['GET'])
@api_required
def api_v1_employees():
    """Get employees list via API"""
    employees = Employee.query.filter_by(status='Active').all()
    return jsonify([{
        'id': emp.id,
        'full_name': emp.full_name,
        'email': emp.email,
        'role': emp.role,
        'region': emp.region
    } for emp in employees])

@app.route('/api/v1/time-entries', methods=['GET', 'POST'])
@api_required
def api_time_entries():
    """Time entries API"""
    if request.method == 'POST':
        data = request.get_json()
        entry = TimeEntry(
            employee_id=g.user.id,
            project_id=data.get('project_id'),
            task_description=data['task_description'],
            start_time=datetime.fromisoformat(data['start_time']),
            end_time=datetime.fromisoformat(data['end_time']) if data.get('end_time') else None,
            category=data.get('category', 'work'),
            billable=data.get('billable', False)
        )
        if entry.end_time:
            entry.duration_hours = (entry.end_time - entry.start_time).total_seconds() / 3600
            entry.status = 'completed'
        else:
            entry.status = 'active'

        db.session.add(entry)
        db.session.commit()
        return jsonify({'id': entry.id, 'status': 'created'}), 201

    # GET request
    entries = TimeEntry.query.filter_by(employee_id=g.user.id).order_by(TimeEntry.start_time.desc()).limit(50).all()
    return jsonify([{
        'id': entry.id,
        'task_description': entry.task_description,
        'start_time': entry.start_time.isoformat(),
        'end_time': entry.end_time.isoformat() if entry.end_time else None,
        'duration_hours': entry.duration_hours,
        'category': entry.category,
        'billable': entry.billable,
        'status': entry.status
    } for entry in entries])

@app.route('/api/v1/expenses', methods=['GET', 'POST'])
@api_required
def api_expenses():
    """Expenses API"""
    if request.method == 'POST':
        data = request.get_json()
        expense = Expense(
            employee_id=g.user.id,
            category=data['category'],
            description=data['description'],
            amount=float(data['amount']),
            currency=data.get('currency', 'USD'),
            expense_date=datetime.fromisoformat(data['expense_date']).date()
        )
        db.session.add(expense)
        db.session.commit()
        return jsonify({'id': expense.id, 'status': 'created'}), 201

    # GET request
    expenses = Expense.query.filter_by(employee_id=g.user.id).order_by(Expense.created_at.desc()).limit(50).all()
    return jsonify([{
        'id': exp.id,
        'category': exp.category,
        'description': exp.description,
        'amount': exp.amount,
        'currency': exp.currency,
        'expense_date': exp.expense_date.isoformat(),
        'status': exp.status
    } for exp in expenses])

# Advanced Analytics Routes
@app.route('/analytics')
@login_required
@role_required('admin','hr')
def analytics_dashboard():
    """Advanced analytics dashboard"""
    # Employee statistics
    total_employees = Employee.query.count()
    active_employees = Employee.query.filter_by(status='Active').count()
    employees_by_region = db.session.query(Employee.region, db.func.count(Employee.id)).group_by(Employee.region).all()

    # Performance metrics
    avg_performance_rating = db.session.query(db.func.avg(PerformanceReview.overall_rating)).scalar() or 0

    # Time tracking analytics
    total_hours = db.session.query(db.func.sum(TimeEntry.duration_hours)).scalar() or 0
    billable_hours = db.session.query(db.func.sum(TimeEntry.duration_hours)).filter(TimeEntry.billable == True).scalar() or 0

    # Expense analytics
    total_expenses = db.session.query(db.func.sum(Expense.amount)).scalar() or 0
    approved_expenses = db.session.query(db.func.sum(Expense.amount)).filter(Expense.status == 'approved').scalar() or 0

    # Recruitment analytics
    total_applications = JobApplication.query.count()
    hired_candidates = JobApplication.query.filter_by(status='hired').count()

    return render_template('analytics.html',
                         total_employees=total_employees,
                         active_employees=active_employees,
                         employees_by_region=employees_by_region,
                         avg_performance_rating=avg_performance_rating,
                         total_hours=total_hours,
                         billable_hours=billable_hours,
                         total_expenses=total_expenses,
                         approved_expenses=approved_expenses,
                         total_applications=total_applications,
                         hired_candidates=hired_candidates)

@app.route('/analytics/export/<report_type>')
@login_required
@role_required('admin','hr')
def analytics_export(report_type):
    """Export analytics data"""
    if report_type == 'employees':
        employees = Employee.query.all()
        # Generate CSV
        output = BytesIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Name', 'Email', 'Role', 'Region', 'Status'])
        for emp in employees:
            writer.writerow([emp.id, emp.full_name, emp.email, emp.role, emp.region, emp.status])
        output.seek(0)
        return send_file(output, mimetype='text/csv', as_attachment=True, download_name='employees_report.csv')

    elif report_type == 'performance':
        reviews = PerformanceReview.query.all()
        output = BytesIO()
        writer = csv.writer(output)
        writer.writerow(['Employee', 'Reviewer', 'Rating', 'Review Type', 'Status', 'Date'])
        for review in reviews:
            writer.writerow([
                review.employee.full_name,
                review.reviewer.username,
                review.overall_rating,
                review.review_type,
                review.status,
                review.created_at.strftime('%Y-%m-%d')
            ])
        output.seek(0)
        return send_file(output, mimetype='text/csv', as_attachment=True, download_name='performance_report.csv')

    flash('Invalid report type', 'danger')
    return redirect(url_for('analytics_dashboard'))

# System Configuration Routes
@app.route('/admin/config')
@login_required
@role_required('admin')
def system_config():
    """System configuration management"""
    configs = SystemConfig.query.order_by(SystemConfig.category, SystemConfig.key).all()
    return render_template('system_config.html', configs=configs)

@app.route('/admin/config/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def system_config_add():
    """Add system configuration"""
    if request.method == 'POST':
        config = SystemConfig(
            key=request.form['key'],
            value=request.form['value'],
            category=request.form['category'],
            description=request.form.get('description'),
            is_public=request.form.get('is_public') == 'on',
            updated_by=g.user.id
        )
        db.session.add(config)
        db.session.commit()

        log_audit_action('create', 'system_config', config.id, f'Added config: {config.key}')
        flash('Configuration added successfully', 'success')
        return redirect(url_for('system_config'))

    return render_template('system_config_form.html')

@app.route('/admin/config/<int:config_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def system_config_edit(config_id):
    """Edit system configuration"""
    config = SystemConfig.query.get_or_404(config_id)

    if request.method == 'POST':
        config.value = request.form['value']
        config.category = request.form['category']
        config.description = request.form.get('description')
        config.is_public = request.form.get('is_public') == 'on'
        config.updated_by = g.user.id
        config.updated_at = datetime.utcnow()

        db.session.commit()
        log_audit_action('update', 'system_config', config.id, f'Updated config: {config.key}')
        flash('Configuration updated successfully', 'success')
        return redirect(url_for('system_config'))

    return render_template('system_config_form.html', config=config)

# API Management Routes
@app.route('/admin/api-keys')
@login_required
@role_required('admin')
def api_keys():
    """API key management"""
    keys = APIKey.query.order_by(APIKey.created_at.desc()).all()
    return render_template('api_keys.html', keys=keys)

@app.route('/admin/api-keys/generate', methods=['POST'])
@login_required
@role_required('admin')
def api_key_generate():
    """Generate a new API key"""
    key = APIKey(
        name=request.form['name'],
        description=request.form.get('description'),
        created_by=g.user.id,
        expires_at=datetime.strptime(request.form['expires_at'], '%Y-%m-%d') if request.form.get('expires_at') else None
    )
    key.generate_key()
    db.session.add(key)
    db.session.commit()

    log_audit_action('create', 'api_key', key.id, f'Generated API key: {key.name}')
    flash('API key generated successfully', 'success')
    return redirect(url_for('api_keys'))

@app.route('/admin/api-keys/<int:key_id>/revoke', methods=['POST'])
@login_required
@role_required('admin')
def api_key_revoke(key_id):
    """Revoke an API key"""
    key = APIKey.query.get_or_404(key_id)
    key.is_active = False
    key.revoked_at = datetime.utcnow()
    key.revoked_by = g.user.id

    db.session.commit()
    log_audit_action('revoke', 'api_key', key.id, f'Revoked API key: {key.name}')
    flash('API key revoked', 'warning')
    return redirect(url_for('api_keys'))

# Customer Insights Routes
@app.route('/customers')
@login_required
@role_required('admin','hr','supervisor')
def customers_list():
    """Customer management"""
    customers = Customer.query.order_by(Customer.created_at.desc()).all()
    return render_template('customers.html', customers=customers)

@app.route('/customers/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def customer_add():
    """Add a new customer"""
    if request.method == 'POST':
        customer = Customer(
            name=request.form['name'],
            email=request.form.get('email'),
            phone=request.form.get('phone'),
            company=request.form.get('company'),
            industry=request.form.get('industry'),
            address=request.form.get('address'),
            notes=request.form.get('notes'),
            created_by=g.user.id
        )
        db.session.add(customer)
        db.session.commit()

        log_audit_action('create', 'customer', customer.id, f'Added customer: {customer.name}')
        flash('Customer added successfully', 'success')
        return redirect(url_for('customers_list'))

    return render_template('customer_form.html')

@app.route('/customers/<int:customer_id>/interactions')
@login_required
def customer_interactions(customer_id):
    """Customer interaction history"""
    customer = Customer.query.get_or_404(customer_id)
    interactions = CustomerInteraction.query.filter_by(customer_id=customer_id).order_by(CustomerInteraction.created_at.desc()).all()
    return render_template('customer_interactions.html', customer=customer, interactions=interactions)

@app.route('/customers/<int:customer_id>/interaction/add', methods=['GET', 'POST'])
@login_required
def customer_interaction_add(customer_id):
    """Add customer interaction"""
    customer = Customer.query.get_or_404(customer_id)

    if request.method == 'POST':
        interaction = CustomerInteraction(
            customer_id=customer_id,
            user_id=g.user.id,
            interaction_type=request.form['interaction_type'],
            subject=request.form['subject'],
            description=request.form.get('description'),
            outcome=request.form.get('outcome'),
            follow_up_date=datetime.strptime(request.form['follow_up_date'], '%Y-%m-%d').date() if request.form.get('follow_up_date') else None
        )
        db.session.add(interaction)
        db.session.commit()

        log_audit_action('create', 'customer_interaction', interaction.id, f'Added interaction for {customer.name}')
        flash('Interaction recorded successfully', 'success')
        return redirect(url_for('customer_interactions', customer_id=customer_id))

    return render_template('customer_interaction_form.html', customer=customer)

# Inventory Tracking Routes
@app.route('/inventory')
@login_required
def inventory_list():
    """Inventory management"""
    if g.user.role == 'admin':
        items = InventoryItem.query.order_by(InventoryItem.name).all()
    else:
        items = InventoryItem.query.filter_by(status='active').order_by(InventoryItem.name).all()

    return render_template('inventory.html', items=items)

@app.route('/inventory/add', methods=['GET', 'POST'])
@login_required
@role_required('admin','hr')
def inventory_add():
    """Add inventory item"""
    if request.method == 'POST':
        item = InventoryItem(
            name=request.form['name'],
            description=request.form.get('description'),
            category=request.form['category'],
            sku=request.form.get('sku'),
            unit_cost=float(request.form.get('unit_cost', 0)),
            unit_price=float(request.form.get('unit_price', 0)),
            current_stock=int(request.form.get('current_stock', 0)),
            minimum_stock=int(request.form.get('minimum_stock', 0)),
            location=request.form.get('location'),
            supplier=request.form.get('supplier')
        )
        db.session.add(item)
        db.session.commit()

        log_audit_action('create', 'inventory_item', item.id, f'Added inventory item: {item.name}')
        flash('Inventory item added successfully', 'success')
        return redirect(url_for('inventory_list'))

    return render_template('inventory_form.html')

@app.route('/inventory/<int:item_id>/transaction', methods=['GET', 'POST'])
@login_required
def inventory_transaction(item_id):
    """Record inventory transaction"""
    item = InventoryItem.query.get_or_404(item_id)

    if request.method == 'POST':
        transaction_type = request.form['transaction_type']
        quantity = int(request.form['quantity'])
        notes = request.form.get('notes')

        # Update stock level
        if transaction_type == 'in':
            item.current_stock += quantity
        elif transaction_type == 'out':
            if item.current_stock >= quantity:
                item.current_stock -= quantity
            else:
                flash('Insufficient stock', 'danger')
                return redirect(url_for('inventory_transaction', item_id=item_id))

        # Record transaction
        transaction = InventoryTransaction(
            item_id=item_id,
            transaction_type=transaction_type,
            quantity=quantity,
            unit_cost=item.unit_cost,
            total_cost=item.unit_cost * quantity,
            performed_by=g.user.id,
            notes=notes
        )
        db.session.add(transaction)
        db.session.commit()

        log_audit_action('create', 'inventory_transaction', transaction.id, f'{transaction_type.upper()} {quantity} units of {item.name}')
        flash('Transaction recorded successfully', 'success')
        return redirect(url_for('inventory_list'))

    return render_template('inventory_transaction.html', item=item)

# Backup and Recovery Routes
@app.route('/admin/backups')
@login_required
@role_required('admin')
def backups_list():
    """Backup management"""
    backups = BackupLog.query.order_by(BackupLog.created_at.desc()).all()
    return render_template('backups.html', backups=backups)

@app.route('/admin/backup/create', methods=['POST'])
@login_required
@role_required('admin')
def backup_create():
    """Create database backup"""
    try:
        # Create backup directory if it doesn't exist
        backup_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backups')
        os.makedirs(backup_dir, exist_ok=True)

        # Generate backup filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f'backup_{timestamp}.db'

        # For SQLite, just copy the database file
        db_path = app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
        if os.path.exists(db_path):
            import shutil
            backup_path = os.path.join(backup_dir, backup_file)
            shutil.copy2(db_path, backup_path)

            # Log the backup
            backup_log = BackupLog(
                backup_type='full',
                filename=backup_file,
                file_path=backup_path,
                file_size=os.path.getsize(backup_path),
                status='completed',
                created_by=g.user.id,
                notes='Automated backup'
            )
            db.session.add(backup_log)
            db.session.commit()

            log_audit_action('create', 'backup', backup_log.id, f'Created backup: {backup_file}')
            flash('Backup created successfully', 'success')
        else:
            flash('Database file not found', 'danger')

    except Exception as e:
        flash(f'Backup failed: {str(e)}', 'danger')

    return redirect(url_for('backups_list'))

@app.route('/admin/backup/download/<int:backup_id>')
@login_required
@role_required('admin')
def backup_download(backup_id):
    """Download backup file"""
    backup = BackupLog.query.get_or_404(backup_id)
    if os.path.exists(backup.file_path):
        return send_file(backup.file_path, as_attachment=True, download_name=backup.filename)
    else:
        flash('Backup file not found', 'danger')
        return redirect(url_for('backups_list'))

@app.route('/admin/backup/restore/<int:backup_id>', methods=['POST'])
@login_required
@role_required('admin')
def backup_restore(backup_id):
    """Restore from backup"""
    backup = BackupLog.query.get_or_404(backup_id)

    if os.path.exists(backup.file_path):
        try:
            # For SQLite, replace the current database
            db_path = app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
            import shutil
            shutil.copy2(backup.file_path, db_path)

            # Log the restore
            restore_log = BackupLog(
                backup_type='restore',
                filename=f'restore_from_{backup.filename}',
                file_path=backup.file_path,
                status='completed',
                created_by=g.user.id,
                notes=f'Restored from backup {backup.filename}'
            )
            db.session.add(restore_log)
            db.session.commit()

            log_audit_action('restore', 'backup', restore_log.id, f'Restored from backup: {backup.filename}')
            flash('Database restored successfully. Please restart the application.', 'success')

        except Exception as e:
            flash(f'Restore failed: {str(e)}', 'danger')
    else:
        flash('Backup file not found', 'danger')

    return redirect(url_for('backups_list'))

# API Endpoints
@app.route('/api/v1/dashboard', methods=['GET'])
@api_required
def api_dashboard():
    """Dashboard data API"""
    # Employee stats
    total_employees = Employee.query.count()
    active_employees = Employee.query.filter_by(status='Active').count()

    # Recent activities
    recent_activities = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(10).all()

    # Time tracking summary
    today_entries = TimeEntry.query.filter(
        TimeEntry.start_time >= datetime.utcnow().date(),
        TimeEntry.employee_id == g.user.id
    ).all()
    today_hours = sum(entry.duration_hours or 0 for entry in today_entries)

    return jsonify({
        'stats': {
            'total_employees': total_employees,
            'active_employees': active_employees,
            'today_hours': today_hours
        },
        'recent_activities': [{
            'action': activity.action,
            'table_name': activity.table_name,
            'timestamp': activity.timestamp.isoformat(),
            'details': activity.details
        } for activity in recent_activities]
    })

@app.route('/api/v1/profile', methods=['GET', 'PUT'])
@api_required
def api_profile():
    """User profile API"""
    if request.method == 'PUT':
        data = request.get_json()
        g.user.email = data.get('email', g.user.email)
        if data.get('password'):
            g.user.set_password(data['password'])
        db.session.commit()
        return jsonify({'status': 'updated'})

    return jsonify({
        'id': g.user.id,
        'username': g.user.username,
        'email': g.user.email,
        'role': g.user.role,
        'created_at': g.user.created_at.isoformat()
    })

@app.route('/api/v1/notifications', methods=['GET'])
@api_required
def api_notifications():
    """Notifications API"""
    # Get pending approvals, upcoming meetings, etc.
    pending_expenses = Expense.query.filter_by(employee_id=g.user.id, status='pending').count()
    upcoming_meetings = Meeting.query.filter(
        Meeting.participants.contains(str(g.user.id)),
        Meeting.date >= datetime.utcnow().date()
    ).count()

    notifications = []
    if pending_expenses > 0:
        notifications.append({
            'type': 'expense_pending',
            'message': f'You have {pending_expenses} pending expense(s) awaiting approval',
            'count': pending_expenses
        })
    if upcoming_meetings > 0:
        notifications.append({
            'type': 'upcoming_meetings',
            'message': f'You have {upcoming_meetings} upcoming meeting(s)',
            'count': upcoming_meetings
        })

    return jsonify({'notifications': notifications})

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

# Context processors
@app.context_processor
def inject_user():
    return {'current_user': g.user if 'user' in g else None}

@app.context_processor
def inject_notifications():
    if 'user' in g:
        pending_count = Expense.query.filter_by(employee_id=g.user.id, status='pending').count()
        return {'pending_expenses_count': pending_count}
    return {'pending_expenses_count': 0}

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def log_audit_action(action, table_name, record_id, details):
    """Log audit action"""
    audit_log = AuditLog(
        user_id=g.user.id if 'user' in g else None,
        action=action,
        table_name=table_name,
        record_id=record_id,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    db.session.add(audit_log)
    db.session.commit()

# Decorators
def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user' not in g or g.user.role not in roles:
                flash('Access denied', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_ENV') == 'development')
