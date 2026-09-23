# 🩺 HIA — Health Insights Agent

> **HIA (Health Insights Agent)** is a production-grade AI-powered healthcare application that transforms static medical diagnostic reports (e.g., blood tests, lab results) into actionable, patient-understandable health intelligence. Built with **Django**, **React.js**, **Groq LPU**, and **OpenAI GPT-4o Vision**, HIA features a hybrid PDF extraction engine and a multi-model failover cascade.

---

## 📌 Key Features

- **Hybrid Document Extraction Engine**:
  - **Text PDFs**: High-speed structural parsing with `pdfplumber`.
  - **Scanned/Image PDFs & Standalone Images**: Automatic fallback to **PyMuPDF page rendering + GPT-4o-mini Vision OCR** for scanned reports.
- **Multi-Model AI Inference Cascade**:
  - **Primary**: `llama-3.3-70b-versatile` (Groq LPU) for ultra-fast medical reasoning.
  - **Secondary**: `gpt-4o-mini` (OpenAI) for vision and reliable structured fallback.
  - **Tertiary**: `llama-3.1-8b-instant` (Groq) for rapid processing.
  - **Fallback**: `gpt-4o` (OpenAI) as high-capacity safety net.
- **Medical Relevance Validation**: Intelligent filtering ensuring only genuine lab and medical diagnostic files are processed.
- **Interactive Medical Chat (RAG Context)**: Session-scoped Q&A powered by document context and conversational memory.
- **Urgency Detection & Appointment Triggering**: AI flags critical biomarker anomalies (`[URGENT_APPOINTMENT_REQUIRED]`) and triggers seamless doctor/hospital appointment scheduling UI.
- **JWT & Role-Based Auth**: Secure user authentication for Patients, Doctors, and Staff.

---

## 🏗️ System Architecture & Workflow

```
[ User Uploads PDF / Image ]
            │
            ▼
[ File Validation & Size Check ]
            │
    ┌───────┴────────────────────────┐
    ▼                                ▼
[ Text-Based PDF ]            [ Scanned / Image PDF ]
  (pdfplumber)                  (PyMuPDF 2x Render)
    │                                │
    │                                ▼
    │                       [ GPT-4o-mini Vision OCR ]
    └───────┬────────────────────────┘
            ▼
[ Medical Term Validation ] (Keyword check for lab terms)
            │
            ▼
[ Multi-Model Cascade Manager ]
 ├── Primary: Groq Llama-3.3-70B
 ├── Secondary: OpenAI GPT-4o-mini
 ├── Tertiary: Groq Llama-3.1-8B
 └── Fallback: OpenAI GPT-4o
            │
            ▼
[ AI Medical Report Analysis ] ──► (Detect Urgency / Flag Anomalies)
            │
            ▼
[ Interactive RAG Q&A Chatbot ]
```

---

## 🛠️ Technology Stack

| Layer | Technology | Description |
| :--- | :--- | :--- |
| **Backend** | Python 3.10+, Django 5.x | REST API, Business logic, Authentication |
| **Frontend** | React.js 18, Vite | Glassmorphism UI, SPA frontend |
| **Primary LLM** | Groq Cloud (Llama 3.3 70B) | Low-latency inference engine |
| **Vision & Fallback**| OpenAI API (GPT-4o-mini, GPT-4o) | OCR for scanned documents & failover |
| **PDF Processing** | `pdfplumber`, `PyMuPDF` (fitz) | Hybrid text & raster rendering |
| **Database** | SQLite (Dev) / PostgreSQL (Prod)| Relational storage for sessions & chat |

---

## 📁 Project Structure & Developer Map

```text
Health_report_analyser/
├── frontend/                   # React SPA Frontend (Vite)
│   ├── src/                    # React components, state, & styling
│   └── vite.config.js          # Build output linked to Django static assets
├── hia_app/                    # Core Django App
│   ├── models.py               # Database schemas (Sessions, Messages, Appointments)
│   ├── views.py                # API View controllers (Upload, Chat, Auth)
│   └── services/               # Core AI & Processing Services
│       ├── ai_service.py       # PDF/Image extraction, Vision OCR, & Chat logic
│       ├── model_manager.py    # Multi-model cascade & rate-limit fallback
│       └── prompts.py          # Clinical specialist system prompts
├── hia_project/                # Django project settings & configuration
│   ├── settings.py             # App configuration & env variables
│   └── urls.py                 # Core routing table
├── manage.py                   # Django CLI entrypoint
└── requirements.txt            # Python dependencies
```

---

## ⚙️ Installation & Developer Setup

### 1. Prerequisites
- **Python 3.10+**
- **Node.js 18+**
- **API Keys**: Groq API Key and OpenAI API Key

### 2. Virtual Environment Setup
```bash
# Clone the repository
git clone https://github.com/monudbg/Health_report_analyser.git
cd Health_report_analyser

# Create & activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
```

### 3. Environment Variables Configuration
Create a `.env` file in the project root directory:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
OPENAI_API_KEY=sk-proj-your_openai_api_key_here
SECRET_KEY=your_django_secret_key
DEBUG=True
```

### 4. Build Frontend & Run Server
```bash
# Build React Frontend
cd frontend
npm install
npm run build
cd ..

# Run Migrations & Start Server
python manage.py migrate
python manage.py runserver
```
Visit `http://127.0.0.1:8000` in your web browser.

---

## 👨‍💻 Developer Notes & Code Overview

- **`hia_app/services/ai_service.py`**: Handles document extraction using a two-stage fallback (`pdfplumber` $\to$ `PyMuPDF` + `GPT-4o-mini`). Includes chat history formatting for RAG responses.
- **`hia_app/services/model_manager.py`**: Implements an Object-Oriented multi-tier fallback mechanism using `ModelTier` enums and automated retry logic for rate limits.

---

## 📜 License & Acknowledgments

- Developed by **Monu Manish** (IIIT Una).
