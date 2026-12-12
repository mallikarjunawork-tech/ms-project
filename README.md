# EventFlow — Smart Event Management System

A lightweight, beginner-friendly **Smart Event Management System** built with **Python Flask**, **SQLite**, **HTML**, **CSS**, and **JavaScript**.

## Features

- **Modern Dashboard**: View KPI cards for Total Events, Upcoming Events, Total Registrations, and Capacity Utilization.
- **Event Management (CRUD)**: Create, edit, and delete events with capacity, date, time, category, and venue details.
- **Upcoming & Past Views**: Dedicated tabs for All Events, Upcoming Events, Past Events, and Participants Directory.
- **Participant Registration**: Register participants for events with capacity checks, duplicate-email prevention, and instant cancellation.
- **Search & Filter**: Live search by title, description, or location, plus category filtering and sorting.
- **SQLite Persistence**: Lightweight zero-config database with foreign-key cascading deletes.
- **Health Check Endpoint**: `GET /health` verifies application and SQLite database connectivity.
- **Automated Testing & CI**: Includes a `pytest` suite and GitHub Actions CI workflow.
- **Docker Ready**: Includes `Dockerfile` and `.dockerignore` for containerized runs.

## Project Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml          # GitHub Actions CI workflow (pytest + Docker build)
├── static/
│   ├── css/
│   │   └── style.css       # Responsive dashboard styles
│   └── js/
│       └── main.js         # Interactive frontend logic & API calls
├── templates/
│   └── index.html          # Main dashboard UI template
├── tests/
│   ├── __init__.py
│   └── test_app.py         # Automated pytest suite
├── .dockerignore
├── .gitignore
├── app.py                  # Flask application factory & REST API routes
├── database.py             # SQLite schema, connection helper & sample data seeder
├── Dockerfile              # Production container configuration
├── README.md
└── requirements.txt
```

## Running Locally

### Prerequisites

- Python 3.10+ installed

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the Application

```bash
python app.py
```

Open your browser and visit:

- **Dashboard**: `http://127.0.0.1:5000`
- **Health Check**: `http://127.0.0.1:5000/health`

> Tip: Click **Load Sample Data** in the top navigation bar (or empty state) to populate sample upcoming events and registrations.

## Running Automated Tests

```bash
pytest -v
```

## Running with Docker (Optional)

Build the Docker image:

```bash
docker build -t eventflow-app .
```

Run the container (persisting the SQLite database in a Docker volume):

```bash
docker run -d -p 5000:5000 -v eventflow_data:/app/data --name eventflow eventflow-app
```

Check health:

```bash
curl http://127.0.0.1:5000/health
```

## API Endpoints Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Render the web dashboard |
| `GET` | `/health` | Check application and database health |
| `GET` | `/api/stats` | Get total events, upcoming events, and registration stats |
| `GET` | `/api/events` | List events (`?q=`, `?category=`, `?status=upcoming\|past`, `?sort=`) |
| `POST` | `/api/events` | Create a new event |
| `GET` | `/api/events/<id>` | Get event details and its registered participants |
| `PUT` | `/api/events/<id>` | Update an existing event |
| `DELETE` | `/api/events/<id>` | Delete an event and its registrations |
| `GET` | `/api/events/<id>/registrations` | List participants for a specific event |
| `POST` | `/api/events/<id>/registrations` | Register a participant for an event |
| `GET` | `/api/registrations` | List all registrations (`?q=` search) |
| `DELETE` | `/api/registrations/<id>` | Cancel a participant registration |
| `POST` | `/api/demo` | Load sample events and participants if database is empty |
