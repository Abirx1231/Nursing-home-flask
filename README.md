# Nursing Home App — Flask + SQLite Starter

A small local-only app that runs on `http://127.0.0.1:5000`, stores data in SQLite, and lets you manage:
- Residents (clients)
- Rooms & Beds
- Stays (check-in/check-out)
- Company phone numbers
- Phone assignments to residents
- Notes per resident

## Quick start

### 1) Create and activate a virtual environment
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 2) Install dependencies
```bash
pip install -r requirements.txt
```

### 3) Initialize the database (creates SQLite file and seeds a few rows)
```bash
python db_init.py
```

### 4) Run the app
```bash
python app.py
```

Open your browser at: http://127.0.0.1:5000

## Notes
- This is a simple starter. No user auth yet.
- Data file: `nursing_home.db` in the project folder.
- Backups: copy the `.db` file to a safe place (app can run offline).
