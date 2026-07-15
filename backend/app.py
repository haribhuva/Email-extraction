import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Ensure the root folder and backend are in the Python path
backend_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(backend_dir)
sys.path.append(root_dir)
sys.path.append(backend_dir)

from fastapi import FastAPI, BackgroundTasks, HTTPException, Header, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from pymongo import MongoClient
import uuid

from backend.constants import (
    MONGO_DB_URL,
    MONGO_DB_NAME,
    MONGO_CLEAN_COLLECTION_NAME,
    MONGO_MONITORED_COLLECTION_NAME,
    MONGO_CONTACTS_COLLECTION,
)

# pyrefly: ignore [missing-import]
from pipeline.training_pipeline import TrainingPipeline
# pyrefly: ignore [missing-import]
from logger import logging


logger = logging.getLogger("api")

app = FastAPI(title="Email Extraction Pipeline API")

# Add CORS middleware to allow requests from the frontend if needed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state to track pipeline status
pipeline_state = {
    "is_running": False,
    "last_run_status": "Idle", # Idle, Running, Completed, Failed
    "error_message": None,
    "pipeline_type": None  # "full" or "half"
}

# MongoDB Connection
client = MongoClient(MONGO_DB_URL)
db = client["EmailDB"]
clean_col = db[MONGO_CLEAN_COLLECTION_NAME]
monitored_col = db[MONGO_MONITORED_COLLECTION_NAME]
contacts_col = db[MONGO_CONTACTS_COLLECTION]

# Pydantic Models
class LoginRequest(BaseModel):
    email: str
    password: str

class SetupRequest(BaseModel):
    email: str
    password: str
    confirm_password: str

class UpdatePasswordRequest(BaseModel):
    current_password: str
    new_password: str

def run_pipeline_task():
    global pipeline_state
    try:
        pipeline_state["is_running"] = True
        pipeline_state["last_run_status"] = "Running"
        pipeline_state["error_message"] = None
        
        logger.info("Starting background full pipeline task...")
        pipeline_state["pipeline_type"] = "full"
        pipeline = TrainingPipeline()
        pipeline.run_pipeline()
        
        pipeline_state["last_run_status"] = "Completed"
        logger.info("Background pipeline task completed successfully.")
        
    except Exception as e:
        pipeline_state["last_run_status"] = "Failed"
        pipeline_state["error_message"] = str(e)
        logger.error(f"Background pipeline task failed: {e}", exc_info=True)
    finally:
        pipeline_state["is_running"] = False

@app.post("/api/run-pipeline")
async def trigger_pipeline(background_tasks: BackgroundTasks):
    global pipeline_state
    
    if pipeline_state["is_running"]:
        return {"status": "error", "message": "Pipeline is already running."}
        
    background_tasks.add_task(run_pipeline_task)
    return {"status": "success", "message": "Full pipeline started in the background."}


@app.get("/api/status")
async def get_status():
    return pipeline_state

# --- New API Routes for UI ---

@app.post("/api/auth/login")
async def login(req: LoginRequest):
    user = monitored_col.find_one({"email": req.email})
    if not user:
        raise HTTPException(status_code=404, detail="Email not found in monitored accounts.")
    
    if "password" not in user:
        return {"needs_setup": True, "message": "First time login. Please setup a password."}
        
    if user["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid password.")
        
    # Return a mock token (using the email as the token for simplicity)
    return {"token": req.email, "user": {"email": req.email, "name": req.email.split('@')[0]}}

@app.post("/api/auth/setup")
async def setup_password(req: SetupRequest):
    if req.password != req.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
        
    user = monitored_col.find_one({"email": req.email})
    if not user:
        raise HTTPException(status_code=404, detail="Email not found in monitored accounts.")
        
    if "password" in user:
        raise HTTPException(status_code=400, detail="Password already set. Please login.")
        
    monitored_col.update_one(
        {"email": req.email},
        {"$set": {"password": req.password}}
    )
    return {"status": "success", "token": req.email, "user": {"name": user.get("name", "User"), "email": req.email}}

@app.post("/api/auth/update-password")
async def update_password(req: UpdatePasswordRequest, authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split(" ")[1]
    
    user = monitored_col.find_one({"email": token})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if user.get("password") != req.current_password:
        raise HTTPException(status_code=400, detail="Incorrect current password")
        
    monitored_col.update_one({"email": token}, {"$set": {"password": req.new_password}})
    return {"status": "success", "message": "Password updated successfully"}

@app.get("/api/emails")
async def get_unique_emails(date: str = None, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    user_email = authorization.split(" ")[1]
    
    # Use monitored_email field directly
    match_cond = {"monitored_email": user_email}
    
    if date:
        try:
            # Convert YYYY-MM-DD from HTML date picker to D-M-YYYY or DD-M-YYYY as stored in DB
            parts = date.split('-')
            formatted_date = f"{int(parts[2])}-{int(parts[1])}-{parts[0]}"
            match_cond["date"] = formatted_date
        except:
            pass
    
    import re
    email_regex = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
    
    def extract_all_emails(header):
        """Extract ALL email addresses from a header (handles comma-separated recipients)."""
        if not header:
            return []
        return [m.lower() for m in email_regex.findall(header)]
    
    def parse_date(d_str):
        try:
            parts = d_str.split('-')
            return (int(parts[2]), int(parts[1]), int(parts[0]))
        except:
            return (0, 0, 0)
    
    # Single fetch of ALL emails with the fields we need
    all_docs = list(clean_col.find(
        match_cond,
        {"from_header": 1, "to_header": 1, "subject": 1, "name": 1, "date": 1, "_id": 0}
    ))
    
    user_email_lower = user_email.lower()
    # contact_email -> {name, max_date, subjects: set}
    contact_map = {}
    
    for doc in all_docs:
        from_h = doc.get("from_header", "") or ""
        to_h = doc.get("to_header", "") or ""
        from_lower = from_h.lower()
        to_lower = to_h.lower()
        subject = doc.get("subject", "")
        name = doc.get("name", "")
        d_tuple = parse_date(doc.get("date", ""))
        
        # Extract ALL emails from both fields to discover contacts
        all_addrs = set(extract_all_emails(from_h) + extract_all_emails(to_h))
        all_addrs.discard(user_email_lower)
        
        for addr in all_addrs:
            if addr not in contact_map:
                contact_map[addr] = {"name": name or "", "max_date": d_tuple, "subjects": set()}
            
            # Replicate DB $regex behavior: check if this contact's email
            # appears ANYWHERE in from_header OR to_header (case-insensitive substring match)
            if addr in from_lower or addr in to_lower:
                contact_map[addr]["subjects"].add(subject)
            
            if d_tuple > contact_map[addr]["max_date"]:
                contact_map[addr]["max_date"] = d_tuple
            if name and not contact_map[addr]["name"]:
                contact_map[addr]["name"] = name
    
    # Build results — threadCount = len(subjects) which matches the DB query:
    # $match {$or: [{from_header: $regex}, {to_header: $regex}]} -> $group {_id: $subject} -> $count
    results = []
    for addr, data in contact_map.items():
        results.append({
            "email": addr,
            "name": data["name"],
            "threadCount": len(data["subjects"]),
            "max_date_tuple": data["max_date"]
        })
    
    # Sort by most recent date descending
    results.sort(key=lambda x: x['max_date_tuple'], reverse=True)
    for r in results:
        del r['max_date_tuple']
        
    return results

@app.get("/api/emails/{target_email}/subjects")
async def get_email_subjects(target_email: str, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    user_email = authorization.split(" ")[1]
    
    import re
    safe_target = re.escape(target_email)
    match_cond = {
        "monitored_email": user_email,
        "$or": [{"from_header": {"$regex": safe_target, "$options": "i"}}, {"to_header": {"$regex": safe_target, "$options": "i"}}]
    }
    
    pipeline = [
        {"$match": match_cond},
        {"$project": {
            "subject": 1,
            "date": 1,
            "mail_body": 1
        }}
    ]
    
    messages = list(clean_col.aggregate(pipeline))
    
    def parse_date(d_str):
        try:
            parts = d_str.split('-')
            return (int(parts[2]), int(parts[1]), int(parts[0]))
        except:
            return (0,0,0)
            
    subject_map = {}
    for msg in messages:
        sub = msg.get("subject", "")
        if not sub:
            sub = msg.get("mail_body", "")
            
        d_tuple = parse_date(msg.get("date", ""))
        
        if sub not in subject_map:
            subject_map[sub] = {
                "subject": sub,
                "messages": 1,
                "lastDateTuple": d_tuple,
                "lastDate": msg.get("date", "")
            }
        else:
            subject_map[sub]["messages"] += 1
            if d_tuple > subject_map[sub]["lastDateTuple"]:
                subject_map[sub]["lastDateTuple"] = d_tuple
                subject_map[sub]["lastDate"] = msg.get("date", "")
                
    results = list(subject_map.values())
    results.sort(key=lambda x: x["lastDateTuple"], reverse=True)
    
    for r in results:
        del r["lastDateTuple"]
        
    return results

@app.get("/api/emails/{target_email}/thread")
async def get_email_thread(target_email: str, subject: str, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    user_email = authorization.split(" ")[1]
    
    import re
    safe_target = re.escape(target_email)
    
    # Base condition: must be this user's email AND involve the target contact
    email_filter = {"$or": [
        {"from_header": {"$regex": safe_target, "$options": "i"}},
        {"to_header": {"$regex": safe_target, "$options": "i"}}
    ]}
    
    # Try exact subject match first
    match_cond = {
        "$and": [
            {"monitored_email": user_email},
            email_filter,
            {"subject": subject}
        ]
    }
    messages = list(clean_col.find(match_cond, {"_id": 0}))
    
    # If no results, the subject might have been substituted from mail_body (for no-subject emails)
    if not messages and subject:
        match_cond_fallback = {
            "$and": [
                {"monitored_email": user_email},
                email_filter,
                {"$or": [{"subject": ""}, {"subject": None}, {"subject": {"$exists": False}}]},
                {"mail_body": {"$regex": "^" + re.escape(subject[:60]), "$options": "i"}}
            ]
        }
        messages = list(clean_col.find(match_cond_fallback, {"_id": 0}))
    
    # Sort messages by date and time ascending (oldest first = conversation order)
    def sort_key(msg):
        d = msg.get("date", "01-01-1970")
        t = msg.get("time", "00:00:00")
        try:
            parts = d.split('-')
            return (int(parts[2]), int(parts[1]), int(parts[0]), t)
        except:
            return (0, 0, 0, t)
            
    messages.sort(key=sort_key)
    
    return messages

@app.get("/api/emails/search")
async def search_email_by_id(id: str, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    user_email = authorization.split(" ")[1]
    
    msg = clean_col.find_one({"id": id, "monitored_email": user_email}, {"_id": 0})
    if not msg:
        raise HTTPException(status_code=404, detail="Email ID not found.")
        
    return [msg]

@app.get("/api/search")
async def global_search(q: str, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    user_email = authorization.split(" ")[1]
    
    if not q or len(q.strip()) == 0:
        return []

    # Build regex for each word to allow pair/multi-word searching
    words = [word.strip() for word in q.split() if word.strip()]
    
    # We want to search across name, company_name, from_header, to_header, subject, date, time, mail_body
    search_fields = ["name", "company_name", "from_header", "to_header", "subject", "date", "time", "mail_body"]
    
    and_conditions = []
    for word in words:
        # For each word, it must match at least one of the fields
        regex = {"$regex": word, "$options": "i"}
        or_conds = [{field: regex} for field in search_fields]
        and_conditions.append({"$or": or_conds})

    match_cond = {
        "monitored_email": user_email,
        "$and": and_conditions
    }

    # Fetch matching messages (limit to 100 to prevent overwhelming UI)
    messages = list(clean_col.find(match_cond, {"_id": 0}).limit(100))
    
    # Sort messages by date and time
    def sort_key(msg):
        d = msg.get("date", "01-01-1970")
        t = msg.get("time", "00:00:00")
        try:
            parts = d.split('-')
            return (int(parts[2]), int(parts[1]), int(parts[0]), t)
        except:
            return (0, 0, 0, t)
            
    messages.sort(key=sort_key, reverse=True)
    
    return messages

@app.get("/api/overview")
async def get_overview(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    user_email = authorization.split(" ")[1]
    
    match_cond = {"monitored_email": user_email}
    
    total_emails = clean_col.count_documents(match_cond)
    unique_subjects = len(clean_col.distinct("subject", match_cond))
    
    return {
        "total_emails": total_emails,
        "total_threads": unique_subjects,
        "total_contacts": contacts_col.count_documents(match_cond)
    }

@app.get("/api/directory")
async def get_directory(
    authorization: str = Header(None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    user_email = authorization.split(" ")[1]
    
    pipeline = [
        # O(log N) index scan if monitored_email is indexed
        { "$match": { 
            "monitored_email": user_email, 
            "mail_body": { "$exists": True, "$ne": "", "$type": "string" } 
        }},
        # Group by Subject and collect the latest mail body to prevent memory limit errors
        { "$group": {
            "_id": "$subject",
            "date": { "$last": "$date" },
            "time": { "$last": "$time" },
            "from_header": { "$last": "$from_header" },
            "name": { "$last": "$name" },
            "last_body": { "$last": "$mail_body" }
        }},
        # Project the final shape
        { "$project": {
            "_id": 0,
            "subject": "$_id",
            "date": 1,
            "time": 1,
            "from_header": 1,
            "name": 1,
            "mail_bodies": ["$last_body"]
        }},
        # Sort by date descending
        { "$sort": { "date": -1, "time": -1 } }
    ]
    
    results = list(clean_col.aggregate(pipeline))
    
    # Also ensure there is an index on monitored_email for O(log N) performance
    try:
        clean_col.create_index("monitored_email")
    except:
        pass
    
    return results

@app.get("/api/contact-book")
async def get_contact_book(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    user_email = authorization.split(" ")[1]
    
    user = monitored_col.find_one({"email": user_email})
    owner_name = user.get("name", user_email.split('@')[0]) if user else user_email.split('@')[0]
    
    pipeline = [
        { "$match": { "monitored_email": user_email } },
        { "$group": {
            "_id": {
                "from_header": "$from_header",
                "to_header": "$to_header"
            },
            "count": { "$sum": 1 },
            "last_body": { "$last": "$mail_body" },
            "name": { "$last": "$name" }
        }},
        { "$sort": { "count": -1 } },
        { "$project": {
            "_id": 0,
            "from_header": "$_id.from_header",
            "to_header": "$_id.to_header",
            "count": 1,
            "mail_bodies": ["$last_body"],
            "name": 1
        }}
    ]
    
    results = list(clean_col.aggregate(pipeline))
    
    # Format the data for the UI
    interactions = []
    for item in results:
        # Default to 'Unknown' if headers are missing
        from_val = item.get("from_header", "") or "Unknown"
        to_val = item.get("to_header", "") or "Unknown"
        
        # Clean up some common noise if you want, but for now just pass as is
        interactions.append({
            "from": from_val,
            "to": to_val,
            "count": item.get("count", 0),
            "mail_bodies": item.get("mail_bodies", []),
            "name": item.get("name", "")
        })
        
    return {
        "owner": owner_name,
        "interactions": interactions
    }

# Mount the frontend directory to serve static files
frontend_dir = os.path.join(root_dir, "frontend")
os.makedirs(frontend_dir, exist_ok=True)
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
