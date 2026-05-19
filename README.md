# Email Extraction Pipeline

An automated, end-to-end data pipeline that extracts emails via IMAP, transforms and validates the extracted content against a defined schema, and exports the structured data into Google Sheets. The system features a modular Python backend powered by FastAPI for asynchronous task execution and a frontend UI for easy control and monitoring.

## Features

- **Automated Data Ingestion:** Securely extracts unread or filtered raw emails from a Gmail inbox using IMAP and OAuth2.
- **Transformation & Parsing:** Cleans and processes raw email text, converting unstructured strings into a predictable `.json` format.
- **Strict Data Validation:** Cross-references the processed emails against strict data columns defined in `backend/yamls/schema.yaml`.
- **Google Sheets Exporter:** Converts complex dictionaries to a 2D array matrix and seamlessly uploads thousands of records directly to a Google Spreadsheet.
- **Component-based Architecture:** Modular logic separating Client Establishment, Ingestion, Transformation, Validation, and Exporting.
- **Artifact & Log Tracking:** Each pipeline execution maintains an isolated `artifacts/` folder logging operations, raw schemas, and validation YAML reports, coupled with detailed rotating file logs in the `logs/` directory.
- **FastAPI Integration:** Provides REST endpoints to run full pipelines or half pipelines asynchronously as background tasks.
- **Frontend Dashboard:** Simple static HTML/JS/CSS frontend served by the FastAPI application giving real-time tracking of the backend pipeline state.

## Project Structure

```text
Email-extraction/
├── artifacts/             # Execution folders retaining JSON datasets and YAML reports per run
├── backend/               
│   ├── app.py             # FastAPI entrypoint exposing API layer and serving the frontend
│   ├── main.py            # CLI entrypoint for invoking testing pipelines or half-pipelines
│   ├── pipeline/          # Orchestrators sequentially executing component steps
│   ├── components/        # Isolated steps: ingestion, transformation, validation, exporter
│   ├── configurations/    # Auth classes for initializing IMAP and Google Sheets APIs
│   ├── credentials/       # MUST CONTAIN: Gmail_API.json & google_sheet_api.json
│   ├── constants/         # Environment variables and internal path static variables
│   ├── entity/            # Dataclasses tracking configuration boundaries & component artifacts
│   ├── logger/            # Rotating file logging configuration
│   ├── utils/             # Helper / utility python methods
│   └── yamls/             # Contains schema.yaml utilized during validation
├── frontend/              # HTML/CSS/JS files acting as the system's Client UI
└── logs/                  # System runtime execution logs (.log formats)
```

## Prerequisites

- **Python:** Version `>= 3.13.5`
- **Google API Credentials:** You must have set up a Google Cloud Project with the **Gmail API** and **Google Sheets API** enabled.
- **Env variables:** A `.env` file containing the spreadsheet variables (e.g. `EMAIL_ACCOUNT`, `GOOGLE_SPREAD_SHEET_ID`, `SHEET_NAME`).

## Setup and Installation

1. **Clone the repository:**
   ```bash
   git clone <repository_url>
   cd Email-extraction
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv
   
   # For Windows:
   .venv\Scripts\activate
   # For MacOS/Linux:
   source .venv/bin/activate
   ```

3. **Install the dependencies:**
   *(Navigate to the `backend/` directory or run from root if utilizing pyproject/requirements)*
   ```bash
   pip install -r requirements.txt 
   # or `pip install fastapi uvicorn google-api-python-client gspread pyyaml dotenv` based on pyproject.toml
   ```

4. **Credential Setup:**
   Ensure that you download your OAuth `client_secret.json` from the Google Cloud Console and place them appropriately into `backend/credentials/`:
   - `backend/credentials/Gmail_API.json`
   - `backend/credentials/google_sheet_api.json`

5. **Executing the Backend APIs Locally:**
   Run the background FastAPI Application via Uvicorn:
   ```bash
   cd backend
   uvicorn app:app --reload
   ```
   *The Frontend Dashboard will be exposed at http://localhost:8000/*

6. **Triggering pipelines via CLI:**
   ```bash
   # Make sure you are using your venv shell
   python backend/main.py 
   ```
Extract details from the Mail.
