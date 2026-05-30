import pdfplumber
import re
import base64
from PIL import Image
from io import BytesIO
from django.conf import settings
from .model_manager import ModelManager
from .prompts import SPECIALIST_PROMPT


def extract_text_from_pdf(pdf_file):
    """Extract text from uploaded PDF file."""
    try:
        file_size_mb = pdf_file.size / (1024 * 1024)
        if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
            return None, f"File size ({file_size_mb:.1f} MB) exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit."

        text = ""
        with pdfplumber.open(pdf_file) as pdf:
            if len(pdf.pages) > settings.MAX_PDF_PAGES:
                return None, f"PDF exceeds {settings.MAX_PDF_PAGES}-page limit."
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"

        if len(text.strip()) < 20:
            return None, "Could not extract enough text. Ensure the PDF is not scanned."

        medical_terms = [
            "blood", "test", "report", "laboratory", "lab", "patient",
            "reference range", "results", "hemoglobin", "wbc", "rbc",
            "platelet", "glucose", "creatinine", "medical", "diagnostic",
        ]
        matches = sum(1 for t in medical_terms if t in text.lower())
        if matches < 2:
            return None, "The file does not appear to be a medical report."

        return text, None
    except Exception as e:
        return None, f"Error reading PDF: {str(e)}"


def extract_text_from_image(image_file):
    """
    Extract text from an image using Groq's Vision model.
    Since local OCR (Tesseract) might not be available, we use the LLM itself
    to 'see' the report and convert it to structured text first.
    """
    import groq as groq_lib
    client = groq_lib.Groq(api_key=settings.GROQ_API_KEY)

    try:
        # Read and encode image
        image_content = image_file.read()
        base64_image = base64.b64encode(image_content).decode('utf-8')
        
        # Determine mime type
        ext = image_file.name.split('.')[-1].lower()
        mime_type = f"image/{ext}" if ext in ['png', 'jpg', 'jpeg'] else "image/jpeg"

        response = client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all medical data, biomarkers, results, and reference ranges from this blood report image. Output ONLY the raw text data found in the report, structured as text. Do not provide interpretation yet."},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{base64_image}",
                            },
                        },
                    ],
                }
            ],
            max_tokens=1000,
        )
        text = response.choices[0].message.content
        return text, None
    except Exception as e:
        return None, f"Error processing image: {str(e)}"


def generate_analysis(patient_name, age, gender, report_text):
    """Run the LLM analysis pipeline."""
    manager = ModelManager()
    data = (
        f"Patient: {patient_name}\nAge: {age}\nGender: {gender}\n\n"
        f"--- BLOOD REPORT ---\n{report_text}"
    )
    result = manager.generate_analysis(data, SPECIALIST_PROMPT)
    return result


def get_chat_response(query, report_text, history_qs):
    """Generate a follow-up chat answer using Groq (simple context approach)."""
    import groq as groq_lib

    client = groq_lib.Groq(api_key=settings.GROQ_API_KEY)

    # Build messages list
    system_msg = (
        "You are a medical Q&A assistant. Use the following blood report context "
        "to answer the user's question concisely. If you don't know, say so.\n\n"
        "PROACTIVE AGENT BEHAVIOR:\n"
        "1. If the user explicitly asks to book an appointment or see a doctor, "
        "your response MUST include the marker: [BOOK_APPOINTMENT_REQUEST]\n"
        "2. If the user gives permission (e.g., 'Yes', 'Please do', 'Sure') after you or the initial analysis suggested an appointment, "
        "your response MUST include the marker: [BOOK_APPOINTMENT_REQUEST]\n\n"
        f"--- REPORT CONTEXT ---\n{report_text[:4000]}"
    )
    messages = [{"role": "system", "content": system_msg}]

    # Add recent history
    for msg in history_qs.order_by("-created_at")[:6][::-1]:
        if msg.role in ("user", "assistant"):
            messages.append({"role": msg.role, "content": msg.content})

    messages.append({"role": "user", "content": query})

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=500,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: {str(e)}"
