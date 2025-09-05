# Thomas Cook Analytics Dashboard

A FastAPI-based web application for displaying and analyzing call recordings and transcripts from Thomas Cook data.

## Features

- Secure login system with session management
- Display analytics data (total calls, average duration, etc.)
- List all call recordings with phone numbers and timestamps organized by date
- Play audio recordings directly in the browser
- View transcripts for each call with user/assistant conversation format
- Search functionality to filter calls by phone number or date

## Installation

1. Install the required dependencies:

```bash
pip install -r requirements.txt
```

2. Run the application:

```bash
python main.py
```

3. Access the dashboard at http://localhost:5003

4. Login with the default credentials:
   - Username: `admin`
   - Password: `admin`

## Authentication

The dashboard uses a simple authentication system with the following features:

- Login page with username/password authentication
- Session-based authentication using secure cookies
- Logout functionality

To modify user credentials, edit the `cred.json` file in the root directory. The file has the following structure:

```json
{
    "users": [
        {
            "username": "admin",
            "password": "admin"
        },
        {
            "username": "user2",
            "password": "password2"
        }
    ]
}
```

## Data Structure

The application expects the following data structure:

- `/root/tcook_analytics/call_analytics.json` - Contains summary statistics about calls
- `/root/tcook_recs/*.wav` - Contains audio recordings of calls in WAV format
- `/root/tcook_transcripts/*.txt` - Contains transcripts of the calls in text format

## Technologies Used

- FastAPI - Backend web framework
- Jinja2 - HTML templating
- Bootstrap 5 - Frontend styling
- JavaScript - Client-side interactivity
