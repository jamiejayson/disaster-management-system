# GDACS (Global Disaster Alert and Coordination System) Integration Guide

## Overview
Your disaster management system has been enhanced with automatic disaster data integration from the GDACS API. This allows you to automatically fetch real-time disaster information from official sources instead of manually entering disaster data.

## What is GDACS?
GDACS is the Global Disaster Alert and Coordination System operated by the UN Office for Coordination of Humanitarian Affairs (OCHA). It provides real-time information about disasters around the world including:
- **Earthquakes**
- **Floods**
- **Droughts**
- **Tropical Cyclones**
- **Tsunamis**
- **Volcanoes**
- **Wildfires**

Each disaster includes:
- Location (country, coordinates)
- Severity level (Red/Orange/Green alert)
- Event type and description
- Affected population estimates
- Start/end dates

## Installation

The required packages have been added to `requirements.txt`:
```
aio-georss-gdacs==0.10    # GDACS API library
APScheduler==3.10.4        # Scheduled background updates
aiohttp==3.9.1             # Async HTTP client
```

Install them with:
```bash
pip install -r requirements.txt
```

## How to Use

### 1. Manual GDACS Sync (Recommended for testing)

**Admin Dashboard:**
1. Log in as an **admin user**
2. Navigate to the **Admin Dashboard** (Map page)
3. Click the **"Sync GDACS"** button (orange button next to "Add Disaster")
4. Confirm the sync when prompted
5. The system will fetch recent disasters in the background
6. The page will auto-refresh in 3 seconds to show new disasters

**What happens:**
- Fetches the latest disasters from GDACS API
- Stores them in your `disasters` table
- Each GDACS disaster is marked with a unique `external_id` to prevent duplicates
- If a disaster already exists (same `external_id`), it will be updated instead of duplicated

### 2. Automatic Scheduled Syncs

The system automatically syncs GDACS disasters **every 6 hours** in the background. You don't need to do anything - it runs automatically when the app starts.

**To modify the sync interval:**
Edit `app.py`, find the `init_scheduler()` function and change:
```python
scheduler.add_job(
    func=run_gdacs_update,
    trigger='interval',
    hours=6,  # Change this to 3 for every 3 hours, 12 for every 12 hours, etc.
    ...
)
```

### 3. Database Schema Updates

The `disasters` table now includes a new column:
```sql
external_id VARCHAR(255) UNIQUE
```

This column stores the GDACS event ID to:
- Prevent duplicate entries when syncing
- Track which disasters came from GDACS vs manual entry
- Allow updates to existing disasters

**Update your database with the new schema:**
```sql
ALTER TABLE disasters ADD COLUMN external_id VARCHAR(255) UNIQUE;
```

## Data Mapping

Here's how GDACS data is mapped to your disaster table:

| GDACS Field | → | Disaster Table Field |
|---|---|---|
| `event_type` | → | `disaster_type` |
| `title` + `country` | → | `location` |
| `alert_level` | → | `severity_level` |
| `description` | → | `description` |
| `coordinates[0]` | → | `latitude` |
| `coordinates[1]` | → | `longitude` |
| `external_id` | → | `external_id` |

## Configuration Options

### Location Filter
The GDACS API can filter by location. Currently, the integration uses:
```python
home_coordinates=(0, 0),  # Global coverage (no location filter)
filter_radius=None        # No radius filter
```

To sync disasters only within a certain radius from a location, modify `fetch_gdacs_disasters()` in `app.py`:
```python
feed = GdacsFeed(
    session,
    home_coordinates=(40.7128, -74.0060),  # New York coordinates
    filter_radius=1000,  # Within 1000 km radius
    filter_categories=[...]
)
```

### Category Filter
You can filter by disaster types. Currently syncing all types:
```python
filter_categories=["Drought", "Earthquake", "Flood", "Tropical Cyclone", "Tsunami", "Volcano"]
```

Remove any category you don't want, for example, to only get earthquakes and floods:
```python
filter_categories=["Earthquake", "Flood"]
```

## Important Notes

### 1. Data Updates
- When syncing, if a disaster with the same `external_id` already exists, it will be **updated** (not duplicated)
- Manual disasters (added without GDACS) will not have an `external_id` and won't be affected

### 2. Background Processing
- GDACS syncs run in the background without blocking the web interface
- Manual syncs are initiated via the admin button but process asynchronously
- The page auto-refreshes 3 seconds after a manual sync starts

### 3. First-Time Setup
Make sure your database has the updated schema:
```sql
ALTER TABLE disasters ADD COLUMN external_id VARCHAR(255) UNIQUE;
```

If you get an error saying the column already exists, that's fine - it means you're already set up.

### 4. Scheduler in Debug Mode
When running with `debug=True` (Flask development mode), the scheduler only initializes once to avoid duplicate background tasks.

## Troubleshooting

### "GDACS sync is not working"
1. Check terminal output for error messages
2. Verify MySQL is running and connected
3. Make sure all packages are installed: `pip install aio-georss-gdacs APScheduler aiohttp`
4. Check database connection settings in `app.py` `get_db_connection()`

### "I'm getting duplicate disasters"
- If you imported disasters before adding the `external_id` column, some disasters might be duplicated
- Manually delete the older duplicates from the database
- Future syncs will prevent duplicates automatically

### "The scheduled sync is not running"
- Check that scheduler output appears in terminal when app starts (should see: "GDACS scheduler initialized")
- The scheduler runs every 6 hours - wait for that time, or use the manual sync button
- Make sure Flask is running with `debug=True` or `debug=False` consistently (not switched mid-run)

### "Sync button doesn't work"
1. Make sure you're logged in as an admin
2. Check browser console (F12 → Console) for JavaScript errors
3. Check Flask terminal for any error messages
4. Verify the `/sync-gdacs` route is accessible

## API Documentation

### Main Function: `fetch_gdacs_disasters()`
Async function that fetches GDACS data and stores it in the database.

**Parameters:**
- Uses global `home_coordinates` and filter settings
- Creates an async HTTP session to GDACS API
- Processes each entry and stores/updates in database

**Returns:**
- `True` if sync successful
- `False` if sync failed

### Route: `/sync-gdacs` (POST)
Admin-only endpoint to trigger manual GDACS sync.

**Authentication:** Requires login + admin user type

**Response:**
```json
{
    "success": true,
    "message": "GDACS sync started in background. Check recent disasters!"
}
```

## Common Use Cases

### Use Case 1: Real-Time Disaster Tracking
Disaster management system automatically stays updated with real disasters. Users see the latest disasters without manual admin input.

### Use Case 2: Hybrid Manual + Automatic
- Automatic GDACS syncs keep things current
- Admins can still manually add local/internal disasters
- Both automatic and manual disasters coexist in the system

### Use Case 3: Training Environment
- Test the system with real disaster data
- Disasters automatically appear every 6 hours
- No need to manually create test data

## Example Outputs

When you click "Sync GDACS", you'll see output like:
```
GDACS Update Status: OK
Found 15 disasters
Added new disaster: Earthquake - Turkey
Updated disaster: Flood - Pakistan
Added new disaster: Tropical Cyclone - Philippines
...
GDACS update completed: True
```

The disasters will then appear:
- On the admin map with red/orange/green markers
- In the disasters list
- Available for volunteers to request
- Available for resource requests

## Next Steps

1. **Install dependencies:** `pip install -r requirements.txt`
2. **Update database schema:** Add `external_id` column if not already present
3. **Test manual sync:** Click "Sync GDACS" button on admin dashboard
4. **Configure interval:** Adjust the 6-hour sync interval if needed
5. **Deploy:** System now has automatic disaster updates ready to use

## Support

For issues or questions:
1. Check terminal logs for error messages
2. Verify database connection
3. Ensure all packages are installed
4. Check that admin user is properly configured in database

---

**Last Updated:** March 2026  
**GDACS API Version:** 0.10  
**Integration Status:** Complete and Operational
