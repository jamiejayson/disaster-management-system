# Disaster Management System

A comprehensive Flask-based disaster management system that provides real-time disaster information, volunteer management, and resource coordination.

## Features

### 🗺️ **Real-time Disaster Tracking**
- Integration with GDACS (Global Disaster Alert and Coordination System) API
- Automatic disaster data fetching every 6 hours
- Color-coded disaster markers (Red/Orange/Green severity levels)
- Interactive map visualization

### 👥 **User Management**
- User registration and authentication
- User profiles with country selection
- Admin and regular user roles
- Verified/not verified user status

### 🆘 **Volunteer System**
- Users can volunteer for specific disasters
- Volunteer request management
- Status tracking (Request Processing, Approved, etc.)
- Admin approval workflow

### 📦 **Resource Management**
- Users can request resources for disasters
- Resource category organization
- Request status tracking
- Admin resource fulfillment system

### 🌍 **Personalized Views**
- Users see 10 global + 5 country-specific disasters
- Admin sees all disasters in the system
- Country-based filtering for relevant information

## Technology Stack

- **Backend**: Flask (Python)
- **Database**: MySQL
- **Frontend**: HTML, CSS, JavaScript
- **Map**: Leaflet.js with OpenStreetMap
- **APIs**: GDACS API for real-time disaster data
- **Scheduling**: APScheduler for background tasks

## Requirements

- Python 3.8+
- MySQL 5.7+
- All packages from `requirements.txt`

## Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd dbms-proj
   ```

2. **Create virtual environment** (optional but recommended)
   ```bash
   python -m venv venv
   venv\Scripts\activate   # On Windows
   source venv/bin/activate  # On Mac/Linux
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up the database**
   - Create a MySQL database named `dbmsproj`
   - Update database credentials in `app.py`:
     ```python
     connection = mysql.connector.connect(
         host='localhost',
         database='dbmsproj',
         user='root',      # Your MySQL username
         password='root'   # Your MySQL password
     )
     ```
   - Run the SQL schema from `database_schema.sql`

5. **Run the application**
   ```bash
   python app.py
   ```
   - Access at `http://127.0.0.1:5000/`

## Project Structure

```
.
├── app.py                      # Main Flask application
├── database_schema.sql         # Database schema
├── requirements.txt            # Python dependencies
├── templates/                  # HTML templates
│   ├── admin_map.html         # Admin dashboard
│   ├── admin_resources.html   # Admin resource management
│   ├── admin_user_info.html   # Admin user management
│   ├── admin_volunteer.html   # Admin volunteer management
│   ├── login.html             # Login page
│   ├── map.html               # User dashboard
│   ├── register.html          # Registration page
│   ├── resources.html         # User resource requests
│   ├── user_info.html         # User profile
│   └── volunteer.html         # User volunteer signup
└── README.md                   # This file
```

## Key Features Details

### GDACS Integration
- Automatically fetches top 10 most recent global disasters
- Updates every 6 hours
- Manual sync available via "Sync GDACS" button
- Cleanup mechanism to refresh data

### User Roles

**Admin**
- View all disasters globally
- Sync and manage GDACS data
- Manually add/delete disasters
- Approve volunteer requests
- Manage resource requests

**Regular User**
- View personalized disasters (10 global + 5 from their country)
- Volunteer for disasters
- Request resources
- Manage profile and location

### Database Features
- Foreign key constraints for data integrity
- Automatic timestamps for records
- External ID tracking for GDACS disasters
- User verification status

## API Endpoints

### Authentication
- `GET /` - Redirects to login
- `GET/POST /login` - User login
- `GET/POST /register` - User registration
- `GET /logout` - User logout

### Map & Disasters
- `GET /map` - Display disasters (personalized or all)
- `POST /add-disaster` - Add disaster (admin only)
- `POST /delete-disaster` - Delete disaster (admin only)
- `POST /sync-gdacs` - Sync GDACS disasters (admin only)
- `POST /cleanup-gdacs` - Cleanup GDACS disasters (admin only)

### User Management
- `GET/POST /user-info` - User profile management

### Volunteers
- `GET/POST /volunteer` - Volunteer management

### Resources
- `GET/POST /resources` - Resource request management

## Configuration

### GDACS Sync Interval
Edit the scheduler configuration in `app.py`:
```python
scheduler.add_job(
    func=run_gdacs_update,
    trigger='interval',
    hours=6,  # Change this value
    id='gdacs_update',
    name='Update disasters from GDACS',
    replace_existing=True
)
```

### GDACS Filters
Modify the filter options in `fetch_gdacs_disasters()`:
```python
feed = GdacsFeed(
    session,
    home_coordinates=(0, 0),          # Lat/Lon center
    filter_radius=None,               # Radius in km
    filter_categories=[...]           # Disaster types
)
```

## Usage

1. **Register** a new account or **login**
2. **Set your country** in User Management
3. **View disasters** on the map (personalized to your location)
4. **Volunteer** for disasters you want to help with
5. **Request resources** for affected areas
6. (Admin only) **Sync GDACS** to get latest real-time disaster data

## Database Schema

Key tables:
- `users` - User accounts
- `user_info` - User profile information
- `disasters` - Disaster records with coordinates
- `volunteers` - Volunteer requests
- `resreq` - Resource requests

## Contributing

Feel free to fork this repository and submit pull requests for improvements.

## License

This project is open source and available under the MIT License.

## Support

For issues or questions, please open an issue on GitHub.

---

**Last Updated**: March 2026  
**Version**: 1.0.0
