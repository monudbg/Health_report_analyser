# 🩺 HIA — Health Insights Agent

> **HIA (Health Insights Agent)** is an advanced AI-powered healthcare ecosystem designed to bridge the gap between complex medical diagnostic reports and patient understanding. By combining high-speed AI inference via **Groq**, robust PDF data extraction, and a seamless integrated care pathway, HIA transforms static blood reports into actionable health intelligence.

---

## 🚀 Project Workflow & Detailed Flow

HIA operates on a sophisticated multi-stage pipeline that ensures data accuracy, patient safety, and interactive engagement. Below is the step-by-step breakdown of the project flow:

### 1. Secure Onboarding & Role-Based Access
- **User Authentication**: Built on Django's robust auth system, HIA supports multiple roles including **Patients**, **Doctors**, and **Staff**.
- **Dashboard Hub**: Upon login, patients are greeted with a centralized dashboard showing their active analysis sessions and upcoming appointments.

### 2. Intelligent PDF Extraction & Validation
- **Upload Pipeline**: Users upload their blood test reports in PDF format.
- **Engine**: The system utilizes `pdfplumber` for deep structural analysis of the PDF, extracting both textual biomarkers and tabular data.
- **Medical Validation**: A specialized logic layer checks the extracted text against a medical terminology database (e.g., checking for keywords like "Hemoglobin", "WBC", "Reference Range") to ensure the uploaded file is indeed a valid medical report.

### 3. AI Specialist Analysis (Model Cascade)
- **Cascading Inference**: HIA uses a **Model Manager** that implements a fallback strategy. It first attempts to use high-capacity models like **Llama-3.3-70B** for deep medical reasoning. If the primary model is unavailable, it cascades down to more efficient models (**Llama-3.1-8B**) to ensure 100% uptime.
- **Contextual Processing**: The raw extraction is injected into a **Specialist Prompt** that instructs the AI to act as a senior clinical pathologist.

### 4. Urgency Detection & Risk Assessment
- **Clinical Flagging**: During analysis, the AI looks for critical anomalies. If a biomarker is severely out of range, the system injects a hidden **Urgency Marker** (`[URGENT_APPOINTMENT_REQUIRED]`).
- **Dynamic UI**: This marker triggers the frontend to instantly display a high-priority "Book Appointment" interface, moving the patient from "information" to "action".

### 5. RAG-Powered Interactive Q&A
- **Retrieval-Augmented Generation (RAG)**: Once the analysis is complete, a session-specific chatbot is activated.
- **Contextual Memory**: Every question the user asks is answered strictly using the context of their specific blood report (stored in a hidden system message). This prevents "hallucinations" and ensures the AI doesn't give generic medical advice.

### 6. Automated Appointment & Integrated Care
- **Provider Matching**: If a risk is detected, the patient can select from available **Doctors** or search for nearby **Hospitals**.
- **Session Persistence**: When an appointment is booked, the entire chat history and analysis are linked to the appointment, allowing the attending doctor to review the patient's AI-generated summary beforehand.
- **Confirmation & Archival**: The system sends an automated confirmation email via **SMTP** and archives the session to maintain a clean medical history record.

---

## 🛠️ Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Django 5.x (Python) |
| **Frontend** | React.js 18.x, Vanilla CSS (Premium Glassmorphism), Vite |
| **AI Inference** | Groq Cloud LPU (Llama-3 models) |
| **PDF Processing** | PDFPlumber |
| **Database** | SQLite (Development) / PostgreSQL (Production) |
| **Email Service** | Django SMTP |

---

## 📁 Directory Structure

```text
hia/
├── frontend/               # React SPA Frontend (Vite)
│   ├── src/                # React components & styles
│   └── vite.config.js      # Outputs builds to Django static folder
├── hia_app/                # Core Django application logic
│   ├── services/           # AI & PDF services
│   ├── models.py           # DB Schemas (Sessions, Messages, Appointments)
│   ├── views.py            # Workflow orchestration (Auth, APIs)
│   └── templates/          # Entry point template serving React SPA
├── hia_project/            # Project-wide settings & config
├── manage.py               # Django entry point
└── requirements.txt        # System dependencies
```

---

## ⚙️ Setup & Installation

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ (for building React frontend)
- A valid Groq API Key

### 2. Installation & Run Steps

#### Step A: Setup Backend Environment
```bash
# Setup virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install python dependencies
pip install -r requirements.txt

# Configure environment variables
echo "GROQ_API_KEY=your_key_here" > .env
```

#### Step B: Build React Frontend
```bash
# Navigate to frontend folder, install packages and compile
cd frontend
npm install
npm run build
cd ..
```

#### Step C: Run Database Migrations & Start Server
```bash
# Run migrations
python manage.py migrate

# Start Django development server
python manage.py runserver
```

Open your browser and navigate to `http://127.0.0.1:8000/` to access the application.

---

## 👥 Contributor

- **Monu Manish** (23342) - Project Lead & Full Stack Developer

---
*Created for IIITU Project Phase-II (ITL702)*
