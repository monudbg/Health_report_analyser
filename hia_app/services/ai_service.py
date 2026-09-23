"""
AI Service Layer — Health Insights Agent (HIA)
==============================================

This module provides document processing, OCR extraction, AI medical analysis,
and RAG-based conversational chat logic for medical reports.

Key Architectures:
1. Hybrid Extraction Strategy:
   - Stage 1: Fast text extraction via `pdfplumber` (for native digital PDFs).
   - Stage 2: Fallback Vision OCR via `PyMuPDF` rendering + `OpenAI GPT-4o-mini` (for scanned PDFs).
2. Image OCR: Direct Base64 encoding + `GPT-4o-mini` vision model.
3. Multi-Model Cascade Analysis: Delegates to `ModelManager` for automatic failover.
4. Context-Grounded Q&A Chat: Uses report context + recent chat history with Groq / OpenAI fallback.

Developer Note for Team:
- Maintain medical keyword validation in `extract_text_from_pdf` to reject non-medical uploads early.
- Keep vision OCR resolution scaling at matrix 2x to balance speed and text clarity.
"""

import pdfplumber
import base64
import io
from django.conf import settings
from .model_manager import ModelManager
from .prompts import SPECIALIST_PROMPT
import openai
import groq as groq_lib


# ---------------------------------------------------------------------------
# Helper Functions (Vision & OCR)
# ---------------------------------------------------------------------------

def _vision_ocr_page(base64_image: str, mime_type: str = "image/png") -> str:
    """Send a single page image to GPT-4o-mini and return the extracted raw text.
    
    Args:
        base64_image (str): Base64 encoded image content of the PDF page.
        mime_type (str): Image MIME type (default 'image/png').
        
    Returns:
        str: Extracted text content directly from the visual page layout.
    """
    client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "This is a page from a medical/blood report. "
                            "Extract ALL text exactly as it appears — including patient info, "
                            "test names, values, units, and reference ranges. "
                            "Output only the raw extracted text, no commentary."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{base64_image}"},
                    },
                ],
            }
        ],
        max_tokens=2000,
    )
    return response.choices[0].message.content or ""


def _extract_via_vision(pdf_bytes: bytes) -> tuple[str, str | None]:
    """Convert each PDF page to a PNG image and run OCR with GPT-4o-mini.
    
    Used when pdfplumber fails to extract text (e.g., scanned paper reports).
    
    Args:
        pdf_bytes (bytes): Raw binary data of the uploaded PDF file.
        
    Returns:
        tuple[str, str | None]: (Extracted text, error message if any).
    """
    try:
        import pymupdf  # PyMuPDF (fitz)

        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        if len(doc) > settings.MAX_PDF_PAGES:
            return None, f"PDF exceeds {settings.MAX_PDF_PAGES}-page limit."

        full_text = ""
        for page_num, page in enumerate(doc):
            # Render page at 2x resolution matrix for optimum OCR accuracy
            mat = pymupdf.Matrix(2, 2)
            pix = page.get_pixmap(matrix=mat)
            img_bytes = pix.tobytes("png")
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            page_text = _vision_ocr_page(b64, "image/png")
            full_text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"

        doc.close()
        return full_text.strip(), None
    except Exception as e:
        return None, f"Vision OCR failed: {str(e)}"


# ---------------------------------------------------------------------------
# Public API Methods
# ---------------------------------------------------------------------------

def extract_text_from_pdf(pdf_file):
    """Extract text from an uploaded PDF file with hybrid fallbacks.

    Pipeline Flow for Developers:
    1. Check file size against MAX_UPLOAD_SIZE_MB.
    2. Attempt 1: Fast text extraction with pdfplumber (works for digital PDFs).
    3. Attempt 2: If extracted text < 50 chars (scanned PDF), trigger _extract_via_vision.
    4. Perform medical term matching to reject non-medical files early.
    
    Args:
        pdf_file: Uploaded File object from Django request.FILES.
        
    Returns:
        tuple[str | None, str | None]: (extracted_text, error_message).
    """
    try:
        file_size_mb = pdf_file.size / (1024 * 1024)
        if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
            return None, f"File size ({file_size_mb:.1f} MB) exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit."

        # Read binary once so we can pass to both pdfplumber and PyMuPDF
        pdf_bytes = pdf_file.read()

        # --- Attempt 1: pdfplumber text extraction ---
        text = ""
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if len(pdf.pages) > settings.MAX_PDF_PAGES:
                return None, f"PDF exceeds {settings.MAX_PDF_PAGES}-page limit."
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"

        # --- Attempt 2: Vision OCR for scanned image-based PDFs ---
        if len(text.strip()) < 50:
            text, err = _extract_via_vision(pdf_bytes)
            if err:
                return None, err
            if not text or len(text.strip()) < 20:
                return None, "Could not extract text from the PDF even with vision OCR."

        # --- Step 3: Medical relevance verification ---
        medical_terms = [
            "blood", "test", "report", "laboratory", "lab", "patient",
            "reference range", "results", "hemoglobin", "wbc", "rbc",
            "platelet", "glucose", "creatinine", "medical", "diagnostic",
            "mg/dl", "g/dl", "mmol", "normal", "abnormal", "serum",
        ]
        matches = sum(1 for t in medical_terms if t in text.lower())
        if matches < 2:
            return None, "The file does not appear to be a valid medical/blood report."

        return text, None
    except Exception as e:
        return None, f"Error reading PDF: {str(e)}"


def extract_text_from_image(image_file):
    """Extract medical report text directly from an image file (PNG, JPG, WEBP).

    Args:
        image_file: Uploaded image file object.
        
    Returns:
        tuple[str | None, str | None]: (Extracted text, error message).
    """
    try:
        image_content = image_file.read()
        base64_image = base64.b64encode(image_content).decode("utf-8")

        ext = image_file.name.split(".")[-1].lower()
        mime_type = f"image/{ext}" if ext in ["png", "jpg", "jpeg", "webp", "gif"] else "image/jpeg"

        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Extract all medical data, biomarkers, results, and reference ranges "
                                "from this blood report image. Output ONLY the raw text data found in "
                                "the report, structured as text. Do not provide interpretation yet."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{base64_image}"},
                        },
                    ],
                }
            ],
            max_tokens=1500,
        )
        text = response.choices[0].message.content
        return text, None
    except Exception as e:
        return None, f"Error processing image: {str(e)}"


def generate_analysis(patient_name, age, gender, report_text):
    """Execute AI specialist report analysis with multi-model failover.

    Args:
        patient_name (str): Patient full name.
        age (int/str): Patient age.
        gender (str): Patient gender.
        report_text (str): Extracted report text data.

    Returns:
        dict: Result dict containing 'success', 'content', and 'model_used'.
    """
    manager = ModelManager()
    data = (
        f"Patient: {patient_name}\nAge: {age}\nGender: {gender}\n\n"
        f"--- BLOOD REPORT ---\n{report_text}"
    )
    result = manager.generate_analysis(data, SPECIALIST_PROMPT)
    return result


def get_chat_response(query, report_text, history_qs):
    """Generate a context-grounded conversational answer for user questions.

    Orchestration Strategy:
    1. Inject report context and proactive appointment triggers in System Prompt.
    2. Append last 6 user/assistant messages for chat memory.
    3. Primary: Try Groq `llama-3.3-70b-versatile` for high-speed response.
    4. Secondary: Fall back to OpenAI `gpt-4o-mini` if Groq API key/limit fails.

    Args:
        query (str): User's current chat question.
        report_text (str): Context report text.
        history_qs (QuerySet): Chat history messages queryset.

    Returns:
        str: AI response text.
    """
    system_msg = (
        "You are a medical Q&A assistant. Use the following blood report context "
        "to answer the user's question concisely. If you don't know, say so.\n\n"
        "PROACTIVE AGENT BEHAVIOR:\n"
        "1. If the user explicitly asks to book an appointment or see a doctor, "
        "your response MUST include the marker: [BOOK_APPOINTMENT_REQUEST]\n"
        "2. If the user gives permission (e.g., 'Yes', 'Please do', 'Sure') after you or "
        "the initial analysis suggested an appointment, your response MUST include the marker: "
        "[BOOK_APPOINTMENT_REQUEST]\n\n"
        f"--- REPORT CONTEXT ---\n{report_text[:4000]}"
    )

    messages = [{"role": "system", "content": system_msg}]
    for msg in history_qs.order_by("-created_at")[:6][::-1]:
        if msg.role in ("user", "assistant"):
            messages.append({"role": msg.role, "content": msg.content})
    messages.append({"role": "user", "content": query})

    # --- Primary Provider: Groq Cloud LPU ---
    try:
        client = groq_lib.Groq(api_key=settings.GROQ_API_KEY)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=500,
        )
        return response.choices[0].message.content
    except Exception:
        pass  # Failover to OpenAI

    # --- Secondary Provider: OpenAI API Fallback ---
    try:
        oa_client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
        response = oa_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.7,
            max_tokens=500,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Sorry, I'm unable to respond right now. Error: {str(e)}"
