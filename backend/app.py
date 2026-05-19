import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Ensure the root folder and backend are in the Python path
backend_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(backend_dir)
sys.path.append(root_dir)
sys.path.append(backend_dir)

from fastapi import FastAPI, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.pipeline.training_pipeline import TrainingPipeline
from backend.logger import logging

# Import HalfPipeline from root main.py
sys.path.insert(0, root_dir)
from main import HalfPipeline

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

def run_half_pipeline_task():
    global pipeline_state
    try:
        pipeline_state["is_running"] = True
        pipeline_state["last_run_status"] = "Running"
        pipeline_state["error_message"] = None
        pipeline_state["pipeline_type"] = "half"
        
        logger.info("Starting background half pipeline task...")
        pipeline = HalfPipeline()
        pipeline.run_pipeline()
        
        pipeline_state["last_run_status"] = "Completed"
        logger.info("Background half pipeline task completed successfully.")
        
    except Exception as e:
        pipeline_state["last_run_status"] = "Failed"
        pipeline_state["error_message"] = str(e)
        logger.error(f"Background half pipeline task failed: {e}", exc_info=True)
    finally:
        pipeline_state["is_running"] = False

@app.post("/api/run-half-pipeline")
async def trigger_half_pipeline(background_tasks: BackgroundTasks):
    global pipeline_state
    
    if pipeline_state["is_running"]:
        return {"status": "error", "message": "A pipeline is already running."}
        
    background_tasks.add_task(run_half_pipeline_task)
    return {"status": "success", "message": "Half pipeline started in the background."}

@app.get("/api/status")
async def get_status():
    return pipeline_state

# Mount the frontend directory to serve static files
frontend_dir = os.path.join(root_dir, "frontend")
os.makedirs(frontend_dir, exist_ok=True)
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
