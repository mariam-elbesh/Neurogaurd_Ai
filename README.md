# NeuroGuard

**[Live demo](https://neurogaurdai.vercel.app)**

An AI assistant for post-stroke care. It answers questions from the medical documents you give it, with a separate view for doctors and a separate view for patients.

Built for the Port Said AI Hackathon with team AI Avengers, where it reached the Top 5.

## How it works

- **Answers come from real documents**: PDFs are loaded, split into chunks and embedded into a local vector store, so replies are grounded in the uploaded material instead of the model's own memory.
- **Two front ends**: a doctor view and a patient view over the same knowledge base.
- **Nearby care**: hospital and clinic search through OpenStreetMap (Nominatim).
- **Local data**: doctors, patients and conversations are stored in SQLite.

## Stack

Python, FastAPI, ChromaDB, Groq, PyMuPDF, SQLite, HTML/CSS/JavaScript

## Run it locally

```bash
pip install -r requirements.txt
cd src
uvicorn app:app --reload --port 8000
```

Add your API keys to a `.env` file before starting the server.
