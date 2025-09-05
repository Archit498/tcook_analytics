import os
import json
import glob
import re
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
import uvicorn

app = FastAPI(title="Thomas Cook Analytics")

# Add session middleware
app.add_middleware(SessionMiddleware, secret_key="thomas_cook_analytics_secret_key")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create a static directory for CSS, JS, and other static files
os.makedirs("static", exist_ok=True)

# Mount the static directory
app.mount("/static", StaticFiles(directory="static"), name="static")

# Create templates directory
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
os.makedirs(templates_dir, exist_ok=True)

# Set up Jinja2 templates
templates = Jinja2Templates(directory=templates_dir)

# Path to recordings and transcripts
RECORDINGS_DIR = "/root/tcook_recs"
TRANSCRIPTS_DIR = "/root/tcook_transcripts"
ANALYTICS_DIR = "/root/tcook_analytics"

# Function to load analytics data
def load_analytics():
    try:
        with open(os.path.join(ANALYTICS_DIR, "call_analytics.json"), "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading analytics: {e}")
        return {"error": str(e)}
        
# Function to load credentials
def load_credentials():
    try:
        with open(os.path.join(ANALYTICS_DIR, "cred.json"), "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading credentials: {e}")
        return {"users": [{"username": "admin", "password": "admin"}]}

# Function to get all recordings
def get_recordings():
    recordings = []
    for file_path in glob.glob(os.path.join(RECORDINGS_DIR, "*.wav")):
        filename = os.path.basename(file_path)
        # Extract phone number and timestamp from filename
        parts = filename.replace('.wav', '').split('_')
        
        # Handle different filename formats
        phone_number = "Unknown"
        timestamp = "Unknown"
        provider = ""
        
        # First determine if it's a useronly recording
        if filename.startswith("useronly_"):
            parts = parts[1:]  # Remove the 'useronly' part for further processing
        
        if "rec" in filename and not any(p in filename for p in ["czentrix", "ozonotel"]):
            # Format: rec_+917870038421_2025-02-27 11:13:09.182581.wav
            # or: rec_nan_2025-02-27 11:49:45.541035.wav
            if len(parts) >= 3:
                phone_number = parts[1]
                timestamp_parts = parts[2:]
                timestamp = ' '.join(timestamp_parts)
        elif "czentrix" in filename:
            # Format: czentrix_rec_nan_2025-02-27 17:05:45.303732.wav
            provider = "czentrix"
            if len(parts) >= 4:
                phone_number = parts[2]
                timestamp_parts = parts[3:]
                timestamp = ' '.join(timestamp_parts)
        elif "ozonotel" in filename:
            # Format: ozonotel_rec_+917870038421_2025-02-27 15:55:49.161920.wav
            provider = "ozonotel"
            if len(parts) >= 4:
                phone_number = parts[2]
                timestamp_parts = parts[3:]
                timestamp = ' '.join(timestamp_parts)
        elif "conversation" in filename:
            # Format: conversation_recording_nan_20250226_123127.wav
            if len(parts) >= 3:
                phone_number = parts[2]
                if len(parts) >= 4:
                    # Convert 20250226_123127 to a more readable format
                    date_time = parts[3]
                    if len(date_time) >= 15:
                        year = date_time[0:4]
                        month = date_time[4:6]
                        day = date_time[6:8]
                        hour = date_time[9:11]
                        minute = date_time[11:13]
                        second = date_time[13:15]
                        timestamp = f"{year}-{month}-{day} {hour}:{minute}:{second}"
        
        # Get file size in MB
        file_size = round(os.path.getsize(file_path) / (1024 * 1024), 2)
        
        # Find corresponding transcript
        transcript_path = None
        transcript_content = None
        
        # Normalize the timestamp for matching with transcript files
        normalized_timestamp = timestamp
        if timestamp != "Unknown":
            # Remove microseconds for better matching if present
            if "." in timestamp:
                normalized_timestamp = timestamp.split('.')[0]
        
        # Get all transcript files
        all_transcript_files = glob.glob(os.path.join(TRANSCRIPTS_DIR, "*.txt"))
        
        # Try to find a matching transcript
        for transcript_file in all_transcript_files:
            transcript_filename = os.path.basename(transcript_file)
            
            # Handle phone numbers with or without '+' prefix
            clean_phone = phone_number.replace('+', '')
            transcript_clean_phone = transcript_filename.replace('+', '')
            
            # Match based on provider and phone number first
            if provider and provider in transcript_filename and (phone_number in transcript_filename or clean_phone in transcript_clean_phone):
                # Now check if the timestamp matches (allowing for slight differences in microseconds)
                if normalized_timestamp in transcript_filename or any(normalized_timestamp in part for part in transcript_filename.split('.')):
                    transcript_path = transcript_file
                    break
            # For regular recordings without provider
            elif not provider and phone_number != "Unknown" and (phone_number in transcript_filename or clean_phone in transcript_clean_phone):
                # Check if timestamp matches
                if normalized_timestamp in transcript_filename:
                    transcript_path = transcript_file
                    break
        
        # If we found a transcript, read its content
        if transcript_path:
            try:
                with open(transcript_path, 'r') as f:
                    transcript_content = f.read()
            except Exception as e:
                transcript_content = f"Error reading transcript: {e}"
        
        recordings.append({
            "filename": filename,
            "file_path": file_path,
            "phone_number": phone_number,
            "timestamp": timestamp,
            "file_size_mb": file_size,
            "transcript_path": transcript_path,
            "transcript_content": transcript_content
        })
    
    # Sort recordings by datetime in the filename (newest first)
    def get_datetime_from_filename(filename):
        try:
            # Extract the datetime part from the filename
            # Format is typically: DEV_czentrix_rec_09438078000_2025-03-06 19:21:57.337480.wav
            # or: czentrix_rec_nan_2025-02-27 17:05:45.303732.wav
            match = re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d+)', filename)
            if match:
                return match.group(1)
            return ''
        except Exception as e:
            print(f"Error parsing datetime from filename {filename}: {e}")
            return ''
    
    recordings.sort(key=lambda x: get_datetime_from_filename(x["filename"]), reverse=True)
    
    return recordings

# Dependency to check if user is authenticated
async def get_current_user(request: Request):
    user = request.session.get("user")
    if not user:
        # Instead of raising an exception, return None
        return None
    return user

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    # Check if user is authenticated
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    # Redirect to analytics page
    return RedirectResponse(url="/analytics", status_code=status.HTTP_302_FOUND)

@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    # Check if user is authenticated
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    analytics = load_analytics()
    recordings = get_recordings()
    
    return templates.TemplateResponse(
        "index.html", 
        {
            "request": request, 
            "analytics": analytics,
            "recordings": recordings,
            "username": user
        }
    )
    
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: Optional[str] = None):
    # If user is already logged in, redirect to home
    if request.session.get("user"):
        return RedirectResponse(url="/analytics", status_code=status.HTTP_302_FOUND)
        
    return templates.TemplateResponse(
        "login.html", 
        {
            "request": request,
            "error": error
        }
    )

@app.post("/login", response_class=HTMLResponse)
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    credentials = load_credentials()
    
    # Check if username and password match
    for user in credentials.get("users", []):
        if user.get("username") == username and user.get("password") == password:
            # Set session
            request.session["user"] = username
            return RedirectResponse(url="/analytics", status_code=status.HTTP_302_FOUND)
    
    # If login fails
    return templates.TemplateResponse(
        "login.html", 
        {
            "request": request,
            "error": "Invalid username or password"
        }
    )

@app.get("/logout")
async def logout(request: Request):
    request.session.pop("user", None)
    return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

@app.get("/recording/{filename}")
async def get_recording(filename: str, user: str = Depends(get_current_user)):
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
        
    file_path = os.path.join(RECORDINGS_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type="audio/wav")
    return {"error": "Recording not found"}

@app.get("/transcript/{filename}")
async def get_transcript(filename: str, user: str = Depends(get_current_user)):
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
        
    # First, get all recordings to find the one with the matching filename
    recordings = get_recordings()
    matching_recording = next((r for r in recordings if r["filename"] == filename), None)
    
    if matching_recording and matching_recording["transcript_path"]:
        try:
            with open(matching_recording["transcript_path"], 'r') as f:
                content = f.read()
            return {"content": content}
        except Exception as e:
            return {"error": f"Error reading transcript: {str(e)}"}
    
    # If we didn't find a match through the recordings list, try a direct approach
    parts = filename.replace('.wav', '').split('_')
    
    phone_number = "Unknown"
    timestamp = "Unknown"
    provider = ""
    
    # First determine if it's a useronly recording
    if filename.startswith("useronly_"):
        parts = parts[1:]  # Remove the 'useronly' part for further processing
    
    if "czentrix" in filename:
        provider = "czentrix"
        if len(parts) >= 4:
            phone_number = parts[2]
            timestamp_parts = parts[3:]
            timestamp = ' '.join(timestamp_parts)
    elif "ozonotel" in filename:
        provider = "ozonotel"
        if len(parts) >= 4:
            phone_number = parts[2]
            timestamp_parts = parts[3:]
            timestamp = ' '.join(timestamp_parts)
    elif "rec" in filename:
        if len(parts) >= 3:
            phone_number = parts[1]
            timestamp_parts = parts[2:]
            timestamp = ' '.join(timestamp_parts)
    
    # Normalize the timestamp for matching
    if timestamp != "Unknown" and "." in timestamp:
        normalized_timestamp = timestamp.split('.')[0]
    else:
        normalized_timestamp = timestamp
    
    # Get all transcript files
    all_transcript_files = glob.glob(os.path.join(TRANSCRIPTS_DIR, "*.txt"))
    
    # Try to find a matching transcript
    for transcript_file in all_transcript_files:
        transcript_filename = os.path.basename(transcript_file)
        
        # Handle phone numbers with or without '+' prefix
        clean_phone = phone_number.replace('+', '')
        transcript_clean_phone = transcript_filename.replace('+', '')
        
        # Match based on provider and phone number first
        if provider and provider in transcript_filename and (phone_number in transcript_filename or clean_phone in transcript_clean_phone):
            # Now check if the timestamp matches (allowing for slight differences in microseconds)
            if normalized_timestamp in transcript_filename:
                try:
                    with open(transcript_file, 'r') as f:
                        content = f.read()
                    return {"content": content}
                except Exception as e:
                    return {"error": f"Error reading transcript: {str(e)}"}
        # For regular recordings without provider
        elif not provider and phone_number != "Unknown" and (phone_number in transcript_filename or clean_phone in transcript_clean_phone):
            # Check if timestamp matches
            if normalized_timestamp in transcript_filename:
                try:
                    with open(transcript_file, 'r') as f:
                        content = f.read()
                    return {"content": content}
                except Exception as e:
                    return {"error": f"Error reading transcript: {str(e)}"}
    
    return {"error": "Transcript not found"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5003, reload=True)
