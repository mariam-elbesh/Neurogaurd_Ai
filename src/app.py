"""
app.py
------
FastAPI backend that connects the frontend (Doctor & Patient) to Advanced RAGChat.
Integrates Free OpenStreetMap (Nominatim) for location search.

Run it from inside src:
    uvicorn app:app --reload --port 8000
"""
import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests

from rag_chat import RAGChat
from pdf_loader import load_pdfs
from chunker import build_chunks
from vector_store import build_vector_db
import config

app = FastAPI()

# CORS is enabled so both HTML pages can communicate with this server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- إعداد وتفعيل قاعدة البيانات وملفات الـ PDF ----------------
# تحديد مسار فولدر المشروع الأساسي عشان نوصل للملفات
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) 

# السماح للفرونت إند بالوصول لملفات الـ PDF الموجودة في فولدر data
app.mount("/data", StaticFiles(directory=os.path.join(BASE_DIR, "data")), name="data")

DB_DIR = os.path.join(BASE_DIR, "db")
SQL_FILE = os.path.join(DB_DIR, "database.sql")
DB_PATH = os.path.join(DB_DIR, "neuroguard.db")

def init_db():
    """دالة لإنشاء قاعدة البيانات وقراءة الجداول من ملف database.sql"""
    if not os.path.exists(DB_DIR):
        os.makedirs(DB_DIR)
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    if os.path.exists(SQL_FILE):
        with open(SQL_FILE, 'r', encoding='utf-8') as f:
            sql_script = f.read()
        cursor.executescript(sql_script)
        conn.commit()
        print("✅ تم ربط وتفعيل قاعدة البيانات بنجاح!")
    else:
        print(f"⚠️ تحذير: ملف database.sql غير موجود في المسار: {SQL_FILE}")
        
    conn.close()

init_db()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  
    return conn
# -------------------------------------------------------------

try:
    build_vector_db(build_chunks(load_pdfs()))
    rag = RAGChat()
    startup_error = None
except Exception as e:
    rag = None
    startup_error = str(e)


class ChatRequest(BaseModel):
    message: str


def get_nearby_doctors(location_name: str) -> list:
    """
    يبحث عن أقرب المستشفيات أو المراكز الطبية في الموقع المذكور
    باستخدام خدمة Nominatim المجانية من OpenStreetMap
    """
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": f"hospital in {location_name}",
        "format": "json",
        "limit": 3  # نكتفي بأقرب 3 نتائج
    }
    headers = {
        "User-Agent": "NeuroGuardApp/1.0"
    }
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            doctors = []
            for item in data:
                doctors.append({
                    "name": item.get("name", "مركز طبي / مستشفى"),
                    "address": item.get("display_name", "").split(",")[0],
                    "lat": item.get("lat"),
                    "lon": item.get("lon")
                })
            return doctors
    except Exception as e:
        print(f"⚠️ Error fetching location from OSM: {e}")
        
    return []


# ==========================================
# مسارات جلب البيانات للفرونت إند (API Endpoints)
# ==========================================

@app.get("/api/doctors")
def get_all_doctors():
    """مسار لجلب كل الأطباء من قاعدة البيانات لعرضهم في الفرونت إند"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT doctor_id, full_name, specialization, sub_specialty, consultation_fee, ui_theme FROM Doctors")
        doctors = cursor.fetchall()
        conn.close()
        
        doctors_list = [dict(doc) for doc in doctors]
        return {"status": "success", "data": doctors_list}
        
    except Exception as e:
        return {"status": "error", "message": f"حدث خطأ في جلب بيانات الأطباء: {e}"}


@app.get("/api/patients")
def get_all_patients():
    """مسار لجلب بيانات المرضى (لوحة تحكم الدكتور)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT patient_id, full_name, email, phone_number, blood_group, chronic_diseases FROM Patients")
        patients = cursor.fetchall()
        conn.close()
        
        patients_list = [dict(p) for p in patients]
        return {"status": "success", "data": patients_list}
        
    except Exception as e:
        return {"status": "error", "message": f"حدث خطأ في جلب بيانات المرضى: {e}"}


@app.get("/api/health")
def health():
    if startup_error:
        return {"status": "error", "detail": startup_error}
    return {"status": "ok"}


@app.get("/api/articles")
def get_articles():
    """Returns the uploaded PDF documents available as clinical references."""
    data_folder = Path(config.DATA_FOLDER)
    articles = []
    for file_path in sorted(data_folder.glob("*.pdf"), key=lambda path: path.name.lower()):
        articles.append({
            "title": file_path.stem.replace("_", " ").replace("-", " "),
            "file_name": file_path.name,
            "url": f"/data/{file_path.name}",
            "size_bytes": file_path.stat().st_size,
        })
    return {"status": "success", "data": articles}


@app.post("/api/chat")
def chat(body: ChatRequest):
    if startup_error:
        return {"status": "error", "error": f"The server is not ready: {startup_error}"}

    query = (body.message or "").strip()
    if not query:
        return {"status": "error", "error": "The request body must include 'message'"}

    try:
        # استدعاء العقل الذكي
        result = rag.ask(query)
        
        answer = result if isinstance(result, str) else result.get("answer", "حدث خطأ في توليد الإجابة.")
        is_emergency = False if isinstance(result, str) else result.get("emergency", False)
        location = None if isinstance(result, str) else result.get("location")
        
        doctors_list = []
        if location:
            doctors_list = get_nearby_doctors(location)

        return {
            "status": "success",
            "answer": answer,
            "emergency": is_emergency,
            "location": location,
            "doctors": doctors_list
        }
        
    except Exception as e:
        return {"status": "error", "error": f"An error occurred while generating the response: {e}"}


@app.get("/api/memory")
def get_memory():
    """ترجع المحادثات السابقة لعرضها في ملف المريض"""
    if startup_error:
        return {"error": f"The server is not ready: {startup_error}"}
    return {"memory": rag.memory.as_messages()}


@app.post("/api/clear")
def clear_memory():
    if startup_error:
        return {"error": f"The server is not ready: {startup_error}"}
    rag.memory.clear()
    return {"status": "cleared"}


app.mount("/", StaticFiles(directory=os.path.join(BASE_DIR, "frontend"), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)