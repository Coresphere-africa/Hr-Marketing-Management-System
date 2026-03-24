# CHMMS (CoreSphere HR & Marketing Management System)

A comprehensive Flask-based HR and Marketing Management System designed for field operations, employee management, and business intelligence.

## 🚀 Features

### Core Functionality
- **Employee Management**: Complete CRUD operations with role-based access
- **Visit Tracking**: GPS-enabled field visit logging with real-time updates
- **Meeting Management**: Schedule and track business meetings
- **Commission Calculator**: Automated commission calculations with PDF exports
- **Document Management**: Secure file upload and organization system
- **Calendar Integration**: Google Calendar sync with event management
- **Advanced Reporting**: PDF/Excel export capabilities
- **Audit Logging**: Complete activity tracking for compliance

### Advanced Features
- **Real-time Alerts**: Geo-fencing, time anomalies, and performance monitoring
- **GPS Tracking**: Location-based visit validation
- **Expense Management**: Receipt uploads and approval workflows
- **Performance Analytics**: KPI tracking and reporting
- **Mobile-Responsive**: Bootstrap 5 UI optimized for all devices

## 🛠️ Technology Stack

- **Backend**: Flask 3.0, SQLAlchemy, Python 3.8+
- **Frontend**: Bootstrap 5, JavaScript, FullCalendar.js
- **Database**: SQLite (development) / PostgreSQL (production)
- **File Storage**: Local filesystem with secure upload handling
- **PDF Generation**: ReportLab
- **Deployment**: Render.com ready

## 📋 Prerequisites

- Python 3.8 or higher
- pip package manager
- Git (for version control)

## 🚀 Quick Start (Development)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd chmms
   ```

2. **Create virtual environment**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   # or
   source .venv/bin/activate  # Linux/Mac
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment setup**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **Run the application**
   ```bash
   python app.py
   ```

6. **Access the application**
   - Open: http://127.0.0.1:5000
   - Default admin: `admin` / `admin123`

**Alternative**: Double-click `run.ps1` for automated setup on Windows.

## 🌐 Production Deployment (Render)

### 1. Prepare for Deployment

```bash
# Ensure all files are committed
git add .
git commit -m "Ready for production deployment"
git push origin main
```

### 2. Deploy to Render

1. **Connect Repository**: Link your GitHub repository to Render
2. **Service Configuration**:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn --bind 0.0.0.0:$PORT app:app`
3. **Environment Variables**:
   ```
   SECRET_KEY=your-secure-secret-key
   DATABASE_URL=postgresql://user:password@host:port/database
   FLASK_ENV=production
   ADMIN_USERNAME=admin
   ADMIN_EMAIL=admin@yourdomain.com
   ADMIN_PASSWORD=secure-admin-password
   ```

### 3. Database Setup

For production, use PostgreSQL:
```bash
# Render will automatically create the database
# The app will create tables on first run
```

## 📁 Project Structure

```
chmms/
├── app.py                 # Main application file
├── requirements.txt       # Python dependencies
├── Procfile              # Render deployment configuration
├── .env.example          # Environment variables template
├── README.md             # This file
├── run.ps1               # Windows quick start script
├── static/               # Static assets (CSS, JS, images)
│   └── css/
│       └── style.css
├── templates/            # Jinja2 templates
│   ├── base.html
│   ├── dashboard.html
│   ├── employees.html
│   └── ...
├── uploads/              # File upload directory
│   ├── contracts/
│   ├── photos/
│   ├── reports/
│   └── training/
└── instance/             # SQLite database (development)
```

## 🔐 User Roles & Permissions

- **admin**: Full system access, user management, audit logs
- **hr**: Employee management, reports, areas, assignments
- **supervisor**: Meeting management, visit approvals, team reports
- **field_agent**: Visit logging, personal reports, document access

## 📊 API Endpoints

The system provides RESTful endpoints for:
- Employee management
- Visit tracking
- Document uploads
- Report generation
- Calendar integration

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask secret key | Required |
| `DATABASE_URL` | Database connection string | `sqlite:///chmms.db` |
| `UPLOAD_FOLDER` | File upload directory | `uploads` |
| `MAX_CONTENT_LENGTH` | Max upload size (bytes) | `16777216` |
| `FLASK_ENV` | Environment mode | `production` |

### File Upload Limits

- **Maximum file size**: 16MB
- **Allowed formats**: PDF, DOC, DOCX, XLS, XLSX, TXT, images
- **Storage**: Organized by category (contracts, photos, reports, etc.)

## 🛡️ Security Features

- **Role-based access control**
- **Secure file uploads** with type validation
- **Audit logging** for all critical operations
- **Password hashing** with Werkzeug
- **CSRF protection** on forms
- **SQL injection prevention** with SQLAlchemy

## 📈 Monitoring & Analytics

- **Real-time dashboards** with Chart.js visualizations
- **Performance metrics** and KPI tracking
- **Commission analytics** with detailed breakdowns
- **Visit tracking** with GPS validation
- **Alert system** for anomalies and issues

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Commit changes: `git commit -am 'Add feature'`
4. Push to branch: `git push origin feature-name`
5. Submit a pull request

## 📄 License

This project is proprietary software. All rights reserved.

## 🆘 Support

For support or questions:
- Check the audit logs for system events
- Review the dashboard alerts for issues
- Contact your system administrator

## 🔄 Version History

- **v1.0**: Core HR and marketing functionality
- **v1.1**: Document management and calendar integration
- **v1.2**: Advanced reporting and export features
- **v1.3**: Production deployment and security enhancements
