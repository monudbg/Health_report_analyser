# 🩺 HIA — Health Insights Agent

## Project Documentation & Working Guide

> **HIA (Health Insights Agent)** is an AI-powered medical ecosystem built with **Django** that analyzes blood test reports uploaded as **PDFs or Images (Photos)** and provides detailed, personalized health insights. Users can also ask follow-up questions about their reports through an AI-powered RAG (Retrieval-Augmented Generation) chatbot.

---

## Table of Contents

1. [How the Project Works](#1-how-the-project-works)
2. [Complete Workflow](#2-complete-workflow)
3. [System Architecture](#3-system-architecture)
4. [File-by-File Explanation](#4-file-by-file-explanation)
5. [Technical Terms & Glossary](#5-technical-terms--glossary)
6. [Database Schema](#6-database-schema)
7. [Configuration & Environment](#7-configuration--environment)
8. [How to Run](#8-how-to-run)

---

## 1. How the Project Works

HIA works through the following high-level process:

1. **User Authentication** — A user signs up or logs in via Django's built-in auth system. Credentials are hashed and stored in SQLite.
2. **Report Upload** — The user uploads a blood test report as a **PDF or Image (PNG, JPG, JPEG)** or chooses a built-in sample report.
3. **Data Extraction** — 
   - **PDFs**: Parsed using **PDFPlumber** to extract textual and tabular data.
   - **Images**: Analyzed using **Groq Llama-4 Scout Vision**, which performs high-accuracy OCR to "read" the report contents.
4. **Content Validation** — The extracted text is validated to ensure it contains medical terminology (e.g., "hemoglobin", "glucose", "WBC"). Non-medical files are rejected.
5. **AI Analysis** — The extracted report text, along with patient details, is sent to a cascade of **Groq-hosted LLMs**. The system uses a fail-safe architecture, falling back to smaller models if primary ones are under load.
6. **Follow-up Chat** — After analysis, the user can ask follow-up questions. The system uses **RAG** to ground answers strictly in the patient's report context.
7. **Session Persistence** — All messages (user queries, AI responses, and report metadata) are stored in **Django's SQLite database**, allowing users to return to previous analysis sessions.

---

## 2. Complete Workflow

### 2.1 Authentication Flow

```
User opens app (http://127.0.0.1:8080/)
    ↓
Is user logged in? ──No──→ Show Login Page (React Component)
    │                              ↓
    │                     User enters email + password
    │                              ↓
    │                     Django Auth verifies credentials
    │                              ↓
    │                     Session created (server-side)
    ↓
Redirect to Dashboard with "Create New Analysis Session"
```

### 2.2 Report Analysis Flow

```
User creates new session
    ↓
Choose report source: "Upload File" or "Use Sample Report"
    ↓
[If PDF]   → extract_text_from_pdf() (PDFPlumber)
[If Image] → extract_text_from_image() (Llama-4 Scout Vision)
                    ↓
               Validate content (check for medical terms)
    ↓
User fills Patient Form (Name, Age, Gender)
    ↓
Rate limit check → OK? (max 15/day via AnalysisTracker model)
    ↓
generate_analysis()
    ├── Build prompt with patient data + report text
    └── ModelManager.generate_analysis()
            ├── Try PRIMARY   → Llama-3.3-70B
            ├── Try SECONDARY → Llama-3.1-70B
            ├── Try TERTIARY  → Llama-3.1-8B
            └── Try FALLBACK  → Llama3-70B-8192
    ↓
Save report text as system message (for chat context)
Save analysis as assistant message
Update session title with patient name
    ↓
Display AI-generated health insights via AJAX (no page reload)
```

### 2.3 Follow-up Chat Flow

```
User types a follow-up question
    ↓
AJAX POST → /api/chat/ (JSON body)
    ↓
Extract report context from system message in DB
    ↓
get_chat_response()
    ├── Build messages: system prompt + report context
    ├── Include recent chat history (last 6 messages)
    └── Send to Groq Llama-3.3-70B
    ↓
Save user message + assistant response to DB
    ↓
Return JSON → React renders new chat bubble (no page reload)
```

---

## 3. System Architecture

```
┌──────────────────────────────────────────────────────────┐
│               DJANGO + REACT FRONTEND                     │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ Auth Pages   │  │ Analysis Form│  │  Chat UI       │  │
│  │ (React       │  │ (Upload PDF, │  │  (AJAX-powered │  │
│  │  Components) │  │  Patient     │  │   real-time)   │  │
│  │              │  │  Details)    │  │                │  │
│  └──────┬───────┘  └──────┬───────┘  └───────┬────────┘  │
│         │                 │                   │           │
│  ┌──────┴───────┐  ┌──────┴───────────────────┴────────┐  │
│  │  Sidebar     │  │  Session Detail Page               │  │
│  │  (Sessions,  │  │  (Analysis + Chat in one view)     │  │
│  │   Limits)    │  │                                    │  │
│  └──────────────┘  └───────────────────────────────────┘  │
└────────────────────────────┬─────────────────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │       DJANGO VIEWS LAYER     │
              │  views.py                    │
              │  (Auth + Dashboard + API)    │
              └──────────────┬──────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
┌────────┴─────────┐ ┌──────┴────────┐ ┌────────┴─────────┐
│  AI SERVICE      │ │ MODEL MANAGER │ │  PDF EXTRACTOR   │
│                  │ │               │ │                  │
│ • generate_      │ │ • 4-tier      │ │ • PDFPlumber     │
│   analysis()     │ │   model       │ │   text extraction│
│ • get_chat_      │ │   cascade     │ │ • Content        │
│   response()     │ │ • Groq API    │ │   validation     │
│ • extract_text_  │ │ • Auto-       │ │ • Size/page      │
│   from_pdf()     │ │   fallback    │ │   limit checks   │
│                  │ │               │ │                  │
│                  │ │ PRIMARY:      │ │                  │
│                  │ │  Llama-4-Mav. │ │                  │
│                  │ │ SECONDARY:    │ │                  │
│                  │ │  Llama-3.3-70B│ │                  │
│                  │ │ TERTIARY:     │ │                  │
│                  │ │  Llama-3.1-8B │ │                  │
│                  │ │ FALLBACK:     │ │                  │
│                  │ │  Llama3-70B   │ │                  │
└──────────────────┘ └───────────────┘ └──────────────────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │       DJANGO AUTH LAYER      │
              │  • Built-in User model       │
              │  • Session authentication    │
              │  • Login / Signup / Logout   │
              │  • @login_required decorator │
              └──────────────┬──────────────┘
                             │
                             ↓
┌──────────────────────────────────────────────────────────┐
│                  SQLITE DATABASE (db.sqlite3)             │
│  ┌───────────────┐  ┌────────────────┐  ┌─────────────┐ │
│  │  auth_user    │  │ ChatSession    │  │ ChatMessage  │ │
│  │  (Django)     │  │                │  │              │ │
│  └───────────────┘  └────────────────┘  └─────────────┘ │
│                     ┌─────────────────┐                  │
│                     │ AnalysisTracker │                   │
│                     └─────────────────┘                  │
└──────────────────────────────────────────────────────────┘
```

---

## 4. File-by-File Explanation

### 📁 Root Directory

| File               | Purpose                                                                             |
| ------------------ | ----------------------------------------------------------------------------------- |
| `manage.py`        | Django management command entry point (`runserver`, `migrate`, etc.).               |
| `requirements.txt` | Lists all Python package dependencies needed to run the project.                    |
| `db.sqlite3`       | SQLite database file (auto-created after `migrate`).                                |
| `.gitignore`       | Specifies files/folders that Git should ignore (e.g., `db.sqlite3`, `__pycache__`). |
| `LICENSE`          | MIT open-source license for the project.                                            |

---

### 📁 `hia_project/` — Django Project Configuration

| File          | Purpose                                                                                                                       |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `settings.py` | Central Django settings: installed apps, database config, static files, templates, `GROQ_API_KEY`, upload limits, daily caps. |
| `urls.py`     | Root URL configuration — includes `hia_app.urls` and serves media files in development.                                       |
| `wsgi.py`     | WSGI entry point for production deployment.                                                                                   |
| `__init__.py` | Package init file.                                                                                                            |

---

### 📁 `hia_app/` — Main Django Application

#### `hia_app/models.py` — Database Models

| Model                 | Fields                                          | Purpose                                                               |
| --------------------- | ----------------------------------------------- | --------------------------------------------------------------------- |
| **`ChatSession`**     | `user` (FK), `title`, `created_at`              | Represents one analysis session. Linked to a user, ordered by newest. |
| **`ChatMessage`**     | `session` (FK), `role`, `content`, `created_at` | Stores individual messages. Role is `user`, `assistant`, or `system`. |
| **`AnalysisTracker`** | `user` (FK), `date`, `count`                    | Tracks how many analyses a user has run today. Max 15/day.            |

#### `hia_app/views.py` — All Application Views

| View Function      | URL Pattern             | Method   | What It Does                                                                                   |
| ------------------ | ----------------------- | -------- | ---------------------------------------------------------------------------------------------- |
| `home()`           | `/`                     | GET      | Redirects to dashboard (if logged in) or login page.                                           |
| `login_view()`     | `/login/`               | GET/POST | Renders React login form. On POST, authenticates user via Django auth.                         |
| `signup_view()`    | `/signup/`              | GET/POST | Renders React signup form with password strength meter. Creates user on valid submission.      |
| `logout_view()`    | `/logout/`              | GET      | Logs out user, redirects to login.                                                             |
| `dashboard()`      | `/dashboard/`           | GET      | Shows welcome page with feature cards, session list in sidebar, and daily limit counter.       |
| `new_session()`    | `/session/new/`         | GET      | Creates a new `ChatSession` and redirects to it.                                               |
| `session_detail()` | `/session/<id>/`        | GET      | Displays the analysis form (if no analysis yet), chat history, and chat input for the session. |
| `delete_session()` | `/session/<id>/delete/` | POST     | Deletes a session and all its messages. Requires confirmation.                                 |
| `analyze_report()` | `/api/analyze/`         | POST     | **API endpoint**: Accepts PDF upload + patient details, runs AI analysis, returns JSON.        |
| `chat_message()`   | `/api/chat/`            | POST     | **API endpoint**: Accepts follow-up question (JSON), returns AI response with report context.  |

#### `hia_app/admin.py` — Admin Panel Registrations

All three models (`ChatSession`, `ChatMessage`, `AnalysisTracker`) are registered in the Django admin panel at `/admin/` for easy data management.

#### `hia_app/urls.py` — App URL Routing

Maps all 10 URL patterns to their corresponding view functions. Uses the `hia_app` namespace.

---

### 📁 `hia_app/services/` — AI & Business Logic

| File                   | Class / Function          | What It Does                                                                                                                                                                                                             |
| ---------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`model_manager.py`** | `ModelTier` (Enum)        | Defines four model tiers: `PRIMARY`, `SECONDARY`, `TERTIARY`, `FALLBACK`.                                                                                                                                                |
|                        | `ModelManager`            | Contains the **model cascade configuration**. `generate_analysis()` tries Llama-4 Maverick first, falling back to Llama-3.3-70B, then Llama-3.1-8B, and finally Llama3-70B. Each model is accessed via the **Groq API**. |
| **`ai_service.py`**    | `extract_text_from_pdf()` | Opens PDF using **PDFPlumber**, extracts text page-by-page. Validates file size (20 MB), page count (50), and checks for medical terminology (≥3 medical terms).                                                         |
|                        | `generate_analysis()`     | Formats patient data + report text into a prompt, calls `ModelManager.generate_analysis()` with the specialist medical prompt.                                                                                           |
|                        | `get_chat_response()`     | Builds a message list with system prompt (report context), recent chat history (last 6 messages), and user query. Calls Groq Llama-3.3-70B for a focused answer.                                                         |
| **`prompts.py`**       | `SPECIALIST_PROMPT`       | A detailed medical analyst prompt instructing the LLM to analyze CBC, Liver Function, Metabolic Panel, Lipid Profile, etc. Specifies the output format: disclaimer, risks (with levels), and recommendations.            |
|                        | `SAMPLE_REPORT`           | A realistic mock blood test report with CBC, Metabolic Panel, Lipid Profile, Liver Function, and Thyroid values. Used when the user selects "Use Sample Report".                                                         |

---

### 📁 `hia_app/templates/hia_app/` — HTML Templates (React-enhanced)

| File                 | What It Renders                                                                                                                                                                                           |
| -------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`base.html`**      | Base template with dark theme, Google Fonts (Inter), React 18 + Babel CDN links, and toast notification system.                                                                                           |
| **`login.html`**     | **React component**: Login form with show/hide password toggle (👁️), AJAX submission, loading spinner, and inline error display.                                                                          |
| **`signup.html`**    | **React component**: Signup form with real-time password strength meter (4-segment bar), password match indicator (✅/❌), show/hide toggle, AJAX submission, and client-side validation.                 |
| **`dashboard.html`** | Welcome page with sidebar (sessions list, daily limit counter, logout) and main content area with 4 feature cards (Upload, AI Analysis, Chat, Security).                                                  |
| **`session.html`**   | Session detail page with sidebar, analysis form (PDF upload/sample, patient details), chat message history (styled bubbles), and AJAX chat input. JavaScript handles real-time chat without page reloads. |

---

### 📁 `hia_app/static/hia_app/` — Static Files

| File                | What It Contains                                                                                                                                                                                                   |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`css/style.css`** | Complete **dark premium CSS theme** (700+ lines): CSS variables, glassmorphism cards, gradient buttons, chat bubbles, sidebar layout, password strength bar, animations, responsive breakpoints, custom scrollbar. |
| **`js/main.js`**    | Toast auto-dismiss functionality (5-second timeout).                                                                                                                                                               |

---

### 📁 `IIITU Report Format Project_Phase-2/` — Academic Documentation

| File                            | Purpose                                                                                   |
| ------------------------------- | ----------------------------------------------------------------------------------------- |
| `Review_report1.tex`            | LaTeX report for IIIT Una Phase-2 review with problem definition, objectives, milestones. |
| `README.md`                     | This documentation file.                                                                  |
| `generate_ppt.py`               | Python script to generate the 15-slide PPTX presentation.                                 |
| `HIA_Project_Presentation.pptx` | Generated PowerPoint presentation.                                                        |
| `HIA_Project_Presentation.ppt`  | Copy in .ppt format.                                                                      |

---

## 5. Technical Terms & Glossary

### AI & Machine Learning Terms

| Term                           | Explanation                                                                                                                                                                                                                                                |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **LLM (Large Language Model)** | A deep learning model trained on massive text data that can understand and generate human language. Examples: GPT-4, Llama, Gemini. In HIA, LLMs analyze blood reports and generate health insights.                                                       |
| **Model Cascade / Fallback**   | A strategy where multiple AI models are arranged in order of preference. If the primary model fails (e.g., rate limited), the system retries with the next model. HIA uses a 4-tier cascade: Llama-4 Maverick → Llama-3.3-70B → Llama-3.1-8B → Llama3-70B. |
| **Prompt Engineering**         | The practice of crafting instructions sent to an LLM to get the best output. HIA uses a specialist medical prompt specifying output format, disclaimers, and analytical approach.                                                                          |
| **Token**                      | The basic unit of text an LLM processes. A token is roughly 3–4 characters. LLMs have maximum token limits (e.g., 8192 tokens), constraining input size.                                                                                                   |
| **Temperature**                | A parameter (0.0–1.0) controlling LLM creativity. Lower = more focused. HIA uses 0.7 for analysis (balanced) and 0.7 for chat (conversational).                                                                                                            |

### Software & Framework Terms

| Term           | Explanation                                                                                                                                                              |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Django**     | A Python web framework following the MVT (Model-View-Template) pattern. HIA uses it for URL routing, user authentication, database ORM, and serving templates.           |
| **React**      | A JavaScript library by Meta for building interactive UIs with components. HIA uses React 18 (via CDN + Babel) for the login and signup pages with real-time validation. |
| **Groq**       | A hardware company providing ultra-fast LLM inference via their LPU chips. HIA uses Groq's API to run Llama models with very low latency.                                |
| **PDFPlumber** | A Python library for extracting text, tables, and metadata from PDF files. HIA uses it to extract blood report text page by page.                                        |
| **SQLite**     | A lightweight, file-based relational database. Django uses it by default. All user data, sessions, and chat messages are stored in `db.sqlite3`.                         |
| **CSRF Token** | Cross-Site Request Forgery protection token. Django requires it on all POST forms. React components retrieve it from a hidden form element.                              |
| **AJAX**       | Asynchronous JavaScript And XML — technique for sending HTTP requests without reloading the page. HIA uses `fetch()` for analysis and chat API calls.                    |

### Medical Terms in Code

| Term                           | Where Used           | Meaning                                                                                     |
| ------------------------------ | -------------------- | ------------------------------------------------------------------------------------------- |
| **CBC (Complete Blood Count)** | `prompts.py`         | A common blood test measuring red/white blood cells, hemoglobin, hematocrit, and platelets. |
| **Biomarker**                  | Validation, analysis | A measurable biological indicator in blood (e.g., glucose level, hemoglobin count).         |
| **Reference Range**            | `prompts.py`         | The normal range for a blood test parameter (e.g., Hemoglobin: 12.0–15.5 g/dL).             |

---

## 6. Database Schema

HIA uses Django's ORM with **SQLite** (`db.sqlite3`). Three custom models plus Django's built-in `auth_user`:

### `auth_user` Table (Django built-in)

| Column        | Type         | Description                          |
| ------------- | ------------ | ------------------------------------ |
| `id`          | INTEGER (PK) | Auto-increment user ID.              |
| `username`    | VARCHAR(150) | Set to the user's email address.     |
| `email`       | VARCHAR(254) | User's email address.                |
| `first_name`  | VARCHAR(150) | User's first name.                   |
| `last_name`   | VARCHAR(150) | User's last name.                    |
| `password`    | VARCHAR(128) | Hashed password (PBKDF2 by default). |
| `date_joined` | DATETIME     | Account creation timestamp.          |

### `hia_app_chatsession` Table

| Column       | Type                     | Description                                            |
| ------------ | ------------------------ | ------------------------------------------------------ |
| `id`         | INTEGER (PK)             | Auto-increment session ID.                             |
| `user_id`    | INTEGER (FK → auth_user) | The user who owns this session.                        |
| `title`      | VARCHAR(255)             | Auto-generated title (e.g., "John's Report — Mar 13"). |
| `created_at` | DATETIME                 | When the session was created.                          |

### `hia_app_chatmessage` Table

| Column       | Type                       | Description                                                                                                       |
| ------------ | -------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| `id`         | INTEGER (PK)               | Auto-increment message ID.                                                                                        |
| `session_id` | INTEGER (FK → chatsession) | The session this message belongs to.                                                                              |
| `role`       | VARCHAR(10)                | `"user"`, `"assistant"`, or `"system"`.                                                                           |
| `content`    | TEXT                       | The message text. System messages store report text wrapped in `__REPORT_TEXT__` / `__END_REPORT_TEXT__` markers. |
| `created_at` | DATETIME                   | When the message was sent.                                                                                        |

### `hia_app_analysistracker` Table

| Column    | Type                     | Description                         |
| --------- | ------------------------ | ----------------------------------- |
| `id`      | INTEGER (PK)             | Auto-increment ID.                  |
| `user_id` | INTEGER (FK → auth_user) | The user being tracked.             |
| `date`    | DATE                     | Today's date.                       |
| `count`   | INTEGER                  | Number of analyses performed today. |

---

## 7. Configuration & Environment

### Required: Groq API Key

Set in `hia_project/settings.py`:

```python
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "your-groq-api-key-here")
```

Or set as environment variable:

```bash
export GROQ_API_KEY="gsk_your-groq-api-key"
```

### App Configuration (`hia_project/settings.py`)

| Setting                | Value | Description                           |
| ---------------------- | ----- | ------------------------------------- |
| `GROQ_API_KEY`         | —     | Groq API key for LLM access.          |
| `MAX_UPLOAD_SIZE_MB`   | 20    | Max PDF upload size in megabytes.     |
| `MAX_PDF_PAGES`        | 50    | Max number of pages allowed in a PDF. |
| `ANALYSIS_DAILY_LIMIT` | 15    | Max report analyses per user per day. |

---

## 8. How to Run

### Prerequisites

- Python 3.8+
- A Groq API key (free tier available at [console.groq.com](https://console.groq.com))

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/your-repo/hia.git
cd hia

# 2. Create a virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set your Groq API key (edit hia_project/settings.py or use env var)
export GROQ_API_KEY="gsk_your-groq-api-key"

# 5. Run database migrations
python manage.py makemigrations
python manage.py migrate

# 6. (Optional) Create a superuser for admin panel
python manage.py createsuperuser

# 7. Run the development server
python manage.py runserver 8080
```

The app will open at **http://127.0.0.1:8080/**

- **Login/Signup**: http://127.0.0.1:8080/login/
- **Dashboard**: http://127.0.0.1:8080/dashboard/
- **Admin Panel**: http://127.0.0.1:8080/admin/

---

## Dependencies

| Package                 | Purpose                            |
| ----------------------- | ---------------------------------- |
| `django`                | Web framework (MVT architecture)   |
| `groq`                  | Groq API client for LLM inference  |
| `pdfplumber`            | PDF text and table extraction      |
| `langchain`             | LLM application framework          |
| `langchain-core`        | Core LangChain components          |
| `faiss-cpu`             | CPU-based vector similarity search |
| `sentence-transformers` | Sentence embedding models          |
| `python-pptx`           | PowerPoint generation              |
| `Pillow`                | Image processing                   |

### Frontend (loaded via CDN — no npm required)

| Library    | Version | Purpose                            |
| ---------- | ------- | ---------------------------------- |
| React      | 18.x    | Interactive UI components          |
| ReactDOM   | 18.x    | React DOM rendering                |
| Babel      | Latest  | In-browser JSX transpilation       |
| Inter Font | Latest  | Modern typography via Google Fonts |

---

_This documentation is for the HIA project — Practicum VI, Semester VI, IIIT Una._
