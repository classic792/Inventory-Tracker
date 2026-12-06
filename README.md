# Inventory Tracker

An inventory management application with a React frontend and FastAPI backend.

## Project structure

- `frontend/` — React, Vite, and Tailwind CSS
- `backend/` — FastAPI application and API dependencies

## Requirements

- Node.js and npm
- Python
- MySQL (for database features)

## Setup

### Backend

From the project root:

```bash
cd backend
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload
```

### Frontend

Open a second terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

The frontend runs at `http://localhost:5173` and the backend runs at `http://localhost:8000`.

Create your local `.env` files from the `.env.example` files and update the values for your environment. Do not commit files containing real secrets or credentials.