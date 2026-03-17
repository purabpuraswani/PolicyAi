# PolicyAI

PolicyAI is an intelligent platform that helps citizens discover, understand, and compare government schemes easily.

Government policies are often scattered across multiple portals, written in complex language, and difficult to evaluate for personal eligibility. PolicyAI addresses that gap by combining structured datasets, Agentic AI, and a Retrieval-Augmented Generation pipeline to deliver accurate, personalized policy recommendations.

## Core Idea

The system is designed around four layers:

1. Data Layer
2. Processing Layer
3. AI Agent Layer
4. User Interface

## Stack

- Frontend: React, Tailwind CSS
- Backend: FastAPI or Node.js
- Database: MongoDB or structured JSON storage
- AI: Gemini API
- Vector Database: FAISS

## Repository Contents

- `docs/presentation-script.md`: presentation-ready explanation of the platform
- `data/schemes.json`: structured government scheme dataset for parsing, filtering, retrieval, and comparison
- `backend/`: FastAPI backend exposing overview, search, recommend, and compare endpoints
- `frontend/`: React and Tailwind dashboard for search, eligibility-style filtering, and comparison

## Data Principle

The dataset is the single source of truth. The AI should never invent schemes. It should retrieve relevant scheme records, reason over them, and explain them in simpler language.

## Run The App

### Backend

From the `backend` directory:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs on `http://localhost:8000`.

### Frontend

From the `frontend` directory:

```bash
npm install
npm run dev
```

The UI runs on `http://localhost:5173`.

## Implemented Features

- Policy discovery dashboard with a grounded search experience
- Lightweight multi-agent backend flow: intent, retrieval, filter, reasoning, generation, orchestration
- Recommendation results with simplified explanations and official portal links
- Scheme comparison workflow for side-by-side evaluation
- Structured scheme library driven by the shared JSON dataset

## Notes

- This scaffold uses an in-memory semantic scoring layer designed to be FAISS-ready.
- Gemini integration is intentionally not hardcoded into this baseline so the app stays runnable with the local dataset first.