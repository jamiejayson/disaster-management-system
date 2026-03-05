from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from mysql.connector import Error
from functools import wraps
import asyncio
from aiohttp import ClientSession
from aio_georss_gdacs import GdacsFeed
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
import threading
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Required for sessions

# Global variable for scheduler
scheduler = None
scheduler_lock = threading.Lock()

# Login decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin only decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_type') != 'admin':
            return jsonify({'error': 'Unauthorized access!'}), 403
        return f(*args, **kwargs)
    return decorated_function

# Function to fetch disasters from GDACS API
async def fetch_gdacs_disasters():
    """
    Fetch recent disasters from GDACS and store in database.
    Can filter by radius and/or categories.
    """
    try:
        conn = get_db_connection()
        if not conn:
            print("Database connection failed")
            return False
        
        cursor = conn.cursor(dictionary=True)
        
        async with ClientSession() as session:
            # Create feed with home coordinates (you can modify these)
            # Latitude: 0, Longitude: 0 means global coverage
            feed = GdacsFeed(
                session,
                home_coordinates=(0, 0),
                filter_radius=None,  # None means no radius filtering
                filter_categories=["Drought", "Earthquake", "Flood", "Tropical Cyclone", "Tsunami", "Volcano"]
            )
            
            status, entries = await feed.update()
            
            # Handle status - could be string or enum
            status_str = str(status.name) if hasattr(status, 'name') else str(status)
            
            if 'OK' in status_str:
                print(f"GDACS Update Status: {status_str}")
                print(f"Found {len(entries)} disasters from API")
                
                # Sort by from_date to get most recent, limit to top 10
                try:
                    entries = sorted([e for e in entries if e.from_date], 
                                   key=lambda x: x.from_date, reverse=True)[:10]
                except Exception as e:
                    print(f"Could not sort by date: {e}, using first 10")
                    entries = entries[:10]
                
                print(f"Processing top {len(entries)} most recent disasters")
                
                for entry in entries:
                    try:
                        # Check if disaster already exists by external ID
                        cursor.execute(
                            'SELECT id FROM disasters WHERE external_id = %s',
                            (entry.external_id,)
                        )
                        existing = cursor.fetchone()
                        
                        # Prepare disaster data
                        disaster_type = entry.event_type if entry.event_type else "Unknown"
                        
                        # Location should only contain country name
                        location = entry.country if entry.country else "Unknown Location"
                        
                        severity_level = entry.alert_level if entry.alert_level else "Medium"
                        # Combine title and description for the description field
                        description = ""
                        if entry.title:
                            description = entry.title
                        if entry.description:
                            description = f"{description}\n{entry.description}" if description else entry.description
                        
                        latitude = entry.coordinates[0] if entry.coordinates else None
                        longitude = entry.coordinates[1] if entry.coordinates else None
                        external_id = entry.external_id
                        
                        if existing:
                            # Update existing disaster
                            cursor.execute('''
                                UPDATE disasters 
                                SET disaster_type = %s, location = %s, severity_level = %s, 
                                    description = %s, latitude = %s, longitude = %s
                                WHERE external_id = %s
                            ''', (disaster_type, location, severity_level, description, 
                                  latitude, longitude, external_id))
                            print(f"Updated disaster: {location}")
                        else:
                            # Insert new disaster
                            cursor.execute('''
                                INSERT INTO disasters 
                                (disaster_type, location, severity_level, description, 
                                 latitude, longitude, external_id)
                                VALUES (%s, %s, %s, %s, %s, %s, %s)
                            ''', (disaster_type, location, severity_level, description,
                                  latitude, longitude, external_id))
                            print(f"Added new disaster: {location}")
                        
                        conn.commit()
                    except Exception as e:
                        print(f"Error processing GDACS entry: {e}")
                        conn.rollback()
                
                cursor.close()
                conn.close()
                return True
            else:
                print(f"GDACS Update failed with status: {status_str}")
                cursor.close()
                conn.close()
                return False
                
    except Exception as e:
        print(f"Error fetching GDACS disasters: {e}")
        return False

def run_gdacs_update():
    """
    Wrapper function to run async GDACS update in a thread-safe manner.
    """
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(fetch_gdacs_disasters())
        loop.close()
        print(f"GDACS update completed: {result}")
    except Exception as e:
        print(f"Error in GDACS update task: {e}")

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user_type = request.form['user_type']
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT * FROM users WHERE username = %s AND password = %s AND user_type = %s', 
                         (username, password, user_type))
            user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if user:
                session['user_id'] = user['id']
                session['user_type'] = user['user_type']  # Make sure this is being set
                return redirect(url_for('show_map'))
            else:
                flash('Invalid credentials')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user_type = request.form['user_type']
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            try:
                cursor.execute('INSERT INTO users (username, password, user_type) VALUES (%s, %s, %s)',
                             (username, password, user_type))
                conn.commit()
                flash('Registration successful! Please login.')
                return redirect(url_for('login'))
            except Error as e:
                flash('Registration failed! Username might already exist.')
                print(f"Error: {e}")
            finally:
                cursor.close()
                conn.close()
    return render_template('register.html')

@app.route('/map')
@login_required
def show_map():
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Check if user is admin
        is_admin = session.get('user_type') == 'admin'
        
        if is_admin:
            # Admin sees ALL disasters
            cursor.execute('SELECT * FROM disasters ORDER BY created_at DESC')
            disasters = cursor.fetchall()
        else:
            # Regular user: show personalized disasters
            # Get user's country
            cursor.execute('SELECT country FROM user_info WHERE user_id = %s', (session['user_id'],))
            user_info = cursor.fetchone()
            user_country = user_info['country'] if user_info and user_info['country'] else None
            
            # Get top 10 most recent disasters globally
            cursor.execute('''
                SELECT * FROM disasters 
                ORDER BY created_at DESC 
                LIMIT 10
            ''')
            global_disasters = cursor.fetchall()
            
            # Get top 5 most recent disasters from user's country (if they have a country set)
            country_disasters = []
            if user_country:
                cursor.execute('''
                    SELECT * FROM disasters 
                    WHERE location = %s
                    ORDER BY created_at DESC 
                    LIMIT 5
                ''', (user_country,))
                country_disasters = cursor.fetchall()
            
            # Combine and remove duplicates (by id)
            disaster_ids = {d['id'] for d in global_disasters}
            for d in country_disasters:
                if d['id'] not in disaster_ids:
                    global_disasters.append(d)
                    disaster_ids.add(d['id'])
            
            disasters = global_disasters
        
        cursor.close()
        conn.close()

        if is_admin:
            return render_template('admin_map.html', disasters=disasters)
        else:
            return render_template('map.html', disasters=disasters)

    return "Database connection error", 500

@app.route('/sync-gdacs', methods=['POST'])
@login_required
@admin_required
def sync_gdacs():
    """
    Manually trigger GDACS data sync from the admin panel.
    """
    try:
        # Run the async GDACS fetch in a separate thread
        thread = threading.Thread(target=run_gdacs_update)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'message': 'GDACS sync started in background. Check recent disasters!'}), 200
    except Exception as e:
        return jsonify({'error': f'Error starting GDACS sync: {str(e)}'}), 500

@app.route('/add-disaster', methods=['POST'])
@login_required
def add_disaster():
    # Check if user is admin
    if session.get('user_type') != 'admin':
        return jsonify({'error': 'Unauthorized access!'}), 403
    
    try:
        disaster_type = request.form['disaster_type']
        location = request.form['location']
        severity_level = request.form.get('severity_level', 'Medium')
        description = request.form.get('description', '')
        latitude = request.form.get('latitude')
        longitude = request.form.get('longitude')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            try:
                cursor.execute('''
                    INSERT INTO disasters (disaster_type, location, severity_level, description, latitude, longitude)
                    VALUES (%s, %s, %s, %s, %s, %s)
                ''', (disaster_type, location, severity_level, description, latitude, longitude))
                conn.commit()
                cursor.close()
                conn.close()
                return jsonify({'success': True, 'message': 'Disaster added successfully!'}), 200
            except Error as e:
                print(f"Error: {e}")
                return jsonify({'error': 'Error adding disaster!'}), 500
        else:
            return jsonify({'error': 'Database connection error!'}), 500
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({'error': f'Error: {str(e)}'}), 500

@app.route('/delete-disaster', methods=['POST'])
@login_required
def delete_disaster():
    # Check if user is admin
    if session.get('user_type') != 'admin':
        return jsonify({'error': 'Unauthorized access!'}), 403
    
    try:
        disaster_id = request.form.get('disaster_id')
        
        if not disaster_id:
            return jsonify({'error': 'Disaster ID is required!'}), 400
        
        print(f"Attempting to delete disaster with ID: {disaster_id}")
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            try:
                # First check if disaster exists
                cursor.execute('SELECT id FROM disasters WHERE id = %s', (disaster_id,))
                disaster = cursor.fetchone()
                
                if not disaster:
                    print(f"Disaster with ID {disaster_id} not found")
                    return jsonify({'error': 'Disaster not found!'}), 404
                
                # Delete related records from volunteers table (foreign key dependency)
                print(f"Deleting volunteers for disaster {disaster_id}")
                cursor.execute('DELETE FROM volunteers WHERE disaster_id = %s', (disaster_id,))
                
                # Delete related records from resreq table (resource requests - foreign key dependency)
                print(f"Deleting resource requests for disaster {disaster_id}")
                cursor.execute('DELETE FROM resreq WHERE disaster_id = %s', (disaster_id,))
                
                # Delete the disaster
                print(f"Deleting disaster with ID: {disaster_id}")
                cursor.execute('DELETE FROM disasters WHERE id = %s', (disaster_id,))
                conn.commit()
                print(f"Successfully deleted disaster with ID: {disaster_id}")
                cursor.close()
                conn.close()
                
                return jsonify({'success': True, 'message': 'Disaster deleted successfully!'}), 200
            except Error as e:
                print(f"Database Error: {e}")
                print(f"Error type: {type(e)}")
                return jsonify({'error': f'Database error: {str(e)}'}), 500
        else:
            print("Failed to connect to database")
            return jsonify({'error': 'Database connection error!'}), 500
    except Exception as e:
        print(f"General Error: {e}")
        print(f"Error type: {type(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Error: {str(e)}'}), 500

@app.route('/cleanup-gdacs', methods=['POST'])
@login_required
@admin_required
def cleanup_gdacs():
    """
    Delete all GDACS disasters (identified by external_id) to prepare for fresh import.
    This also cleans up any related volunteer and resource request records.
    """
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection error!'}), 500
        
        cursor = conn.cursor(dictionary=True)
        
        # Get all GDACS disaster IDs
        cursor.execute('SELECT id FROM disasters WHERE external_id IS NOT NULL')
        gdacs_disasters = cursor.fetchall()
        disaster_count = len(gdacs_disasters)
        
        if disaster_count == 0:
            cursor.close()
            conn.close()
            return jsonify({'message': 'No GDACS disasters found to clean up.'}), 200
        
        disaster_ids = [d['id'] for d in gdacs_disasters]
        
        # Delete volunteers for these disasters
        placeholders = ','.join(['%s'] * len(disaster_ids))
        cursor.execute(f'DELETE FROM volunteers WHERE disaster_id IN ({placeholders})', tuple(disaster_ids))
        volunteer_count = cursor.rowcount
        
        # Delete resource requests for these disasters
        cursor.execute(f'DELETE FROM resreq WHERE disaster_id IN ({placeholders})', tuple(disaster_ids))
        resource_count = cursor.rowcount
        
        # Delete the GDACS disasters
        cursor.execute(f'DELETE FROM disasters WHERE id IN ({placeholders})', tuple(disaster_ids))
        conn.commit()
        
        cursor.close()
        conn.close()
        
        print(f"Cleaned up {disaster_count} GDACS disasters, {volunteer_count} volunteers, {resource_count} resource requests")
        
        return jsonify({
            'success': True,
            'message': f'Cleaned up {disaster_count} GDACS disasters. Ready for fresh sync!'
        }), 200
        
    except Exception as e:
        print(f"Cleanup Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Cleanup error: {str(e)}'}), 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/user-info', methods=['GET', 'POST'])
@login_required
def user_info():
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Check if user is admin
        is_admin = session.get('user_type') == 'admin'
        
        if is_admin:
            # Modified query to exclude admin users
            cursor.execute('''
                SELECT u.id, u.username, ui.first_name, ui.last_name, 
                       ui.country, ui.state, ui.phone_number
                FROM users u
                LEFT JOIN user_info ui ON u.id = ui.user_id
                WHERE u.user_type = 'user'
            ''')
            all_users_info = cursor.fetchall()
            cursor.close()
            conn.close()
            return render_template('admin_user_info.html', users_info=all_users_info)
        
        else:
            # Regular user view - handle form submission and display individual info
            if request.method == 'POST':
                first_name = request.form['first_name']
                last_name = request.form['last_name']
                country = request.form['country']
                state = request.form['state']
                phone_number = request.form['phone_number']
                
                # Check if user info already exists
                cursor.execute('SELECT * FROM user_info WHERE user_id = %s', (session['user_id'],))
                existing_info = cursor.fetchone()
                
                if existing_info:
                    # Update existing info
                    cursor.execute('''
                        UPDATE user_info 
                        SET first_name = %s, last_name = %s, country = %s, state = %s, phone_number = %s 
                        WHERE user_id = %s
                    ''', (first_name, last_name, country, state, phone_number, session['user_id']))
                else:
                    # Insert new info
                    cursor.execute('''
                        INSERT INTO user_info (user_id, first_name, last_name, country, state, phone_number)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    ''', (session['user_id'], first_name, last_name, country, state, phone_number))
                
                conn.commit()
                flash('User information saved successfully!')
            
            # Get current user info
            cursor.execute('SELECT * FROM user_info WHERE user_id = %s', (session['user_id'],))
            user_info = cursor.fetchone()
            
            cursor.close()
            conn.close()
            return render_template('user_info.html', user_info=user_info)

    return "Database connection error", 500

@app.route('/volunteer', methods=['GET', 'POST'])
@login_required
def volunteer():
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        is_admin = session.get('user_type') == 'admin'

        if is_admin:
            if request.method == 'POST':
                # Handle status update
                volunteer_id = request.form.get('volunteer_id')
                new_status = request.form.get('new_status')
                cursor.execute('''
                    UPDATE volunteers 
                    SET status = %s 
                    WHERE id = %s
                ''', (new_status, volunteer_id))
                conn.commit()
                flash('Volunteer status updated successfully!')

            # Get all volunteer requests with user and disaster info
            cursor.execute('''
                SELECT v.id, v.status, v.user_id,
                       u.username,
                       ui.first_name, ui.last_name, ui.phone_number,
                       d.disaster_type, d.location
                FROM volunteers v
                JOIN users u ON v.user_id = u.id
                JOIN user_info ui ON u.id = ui.user_id
                JOIN disasters d ON v.disaster_id = d.id
                ORDER BY v.id DESC
            ''')
            volunteer_requests = cursor.fetchall()
            cursor.close()
            conn.close()
            return render_template('admin_volunteer.html', volunteer_requests=volunteer_requests)
        
        else:
            if request.method == 'POST':
                disaster_id = request.form.get('disaster_id')
                
                # Check if user already volunteered for this disaster
                cursor.execute('''
                    SELECT * FROM volunteers 
                    WHERE user_id = %s AND disaster_id = %s
                ''', (session['user_id'], disaster_id))
                
                existing_request = cursor.fetchone()
                if not existing_request:
                    cursor.execute('''
                        INSERT INTO volunteers (user_id, disaster_id, status)
                        VALUES (%s, %s, 'Request Processing')
                    ''', (session['user_id'], disaster_id))
                    conn.commit()
                    flash('Volunteer request submitted successfully!')
                else:
                    flash('You have already volunteered for this disaster.')
            
            # Get all disasters
            cursor.execute('SELECT * FROM disasters')
            disasters = cursor.fetchall()
            
            # Get user's volunteer requests
            cursor.execute('''
                SELECT v.*, d.disaster_type, d.location 
                FROM volunteers v
                JOIN disasters d ON v.disaster_id = d.id
                WHERE v.user_id = %s
                ORDER BY v.id DESC
            ''', (session['user_id'],))
            volunteer_requests = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            return render_template('volunteer.html', 
                                 disasters=disasters,
                                 volunteer_requests=volunteer_requests)
    
    return "Database connection error", 500

@app.route('/resources', methods=['GET', 'POST'])
@login_required
def resources():
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        is_admin = session.get('user_type') == 'admin'

        if is_admin:
            if request.method == 'POST':
                # Handle status update
                request_id = request.form.get('request_id')
                new_status = request.form.get('new_status')
                cursor.execute('''
                    UPDATE resreq 
                    SET status = %s 
                    WHERE id = %s
                ''', (new_status, request_id))
                conn.commit()
                flash('Resource request status updated successfully!')

            # Get all resource requests with user and disaster info
            cursor.execute('''
                SELECT r.id, r.resource_category, r.resource_details, r.status,
                       u.username,
                       d.disaster_type, d.location
                FROM resreq r
                JOIN users u ON r.user_id = u.id
                JOIN disasters d ON r.disaster_id = d.id
                ORDER BY r.id DESC
            ''')
            resource_requests = cursor.fetchall()
            cursor.close()
            conn.close()
            return render_template('admin_resources.html', resource_requests=resource_requests)
        
        else:  # User view
            if request.method == 'POST':
                disaster_id = request.form.get('disaster_id')
                resource_category = request.form.get('resource_category')
                resource_details = request.form.get('resource_details')
                
                cursor.execute('''
                    INSERT INTO resreq (user_id, disaster_id, resource_category, 
                                      resource_details, status)
                    VALUES (%s, %s, %s, %s, 'Request Processing')
                ''', (session['user_id'], disaster_id, resource_category, 
                     resource_details))
                conn.commit()
                flash('Resource request submitted successfully!')
            
            # Get all disasters for dropdown
            cursor.execute('SELECT * FROM disasters')
            disasters = cursor.fetchall()
            
            # Get user's resource requests
            cursor.execute('''
                SELECT r.*, d.disaster_type, d.location 
                FROM resreq r
                JOIN disasters d ON r.disaster_id = d.id
                WHERE r.user_id = %s
                ORDER BY r.id DESC
            ''', (session['user_id'],))
            resource_requests = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            return render_template('resources.html', 
                                 disasters=disasters,
                                 resource_requests=resource_requests)
    
    return "Database connection error", 500

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host='localhost',
            database='dbmsproj',
            user='root',     # Replace with your MySQL username
            password='root'   # Replace with your MySQL password
        )
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def init_scheduler():
    """
    Initialize background scheduler for periodic GDACS updates.
    Runs every 6 hours.
    Only initializes in main process (not in Werkzeug reloader).
    """
    global scheduler
    # Only initialize scheduler in main process (not in Werkzeug reloader)
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not os.environ.get('WERKZEUG_RUN_MAIN'):
        with scheduler_lock:
            if scheduler is None:
                scheduler = BackgroundScheduler()
                # Schedule GDACS update every 6 hours
                scheduler.add_job(
                    func=run_gdacs_update,
                    trigger='interval',
                    hours=6,
                    id='gdacs_update',
                    name='Update disasters from GDACS',
                    replace_existing=True
                )
                scheduler.start()
                print("GDACS scheduler initialized - will update every 6 hours")

if __name__ == '__main__':
    # Initialize scheduler when app starts
    init_scheduler()
    app.run(debug=True) 