"""Views for HIA Django application."""
import json
from datetime import date

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .models import ChatSession, ChatMessage, AnalysisTracker, Appointment, Department, Doctor, Nurse
from .services.ai_service import extract_text_from_pdf, extract_text_from_image, generate_analysis, get_chat_response
from .services.prompts import SAMPLE_REPORT


# ── Auth Views ──────────────────────────────────────────────────
def public_home(request):
    departments = Department.objects.all()
    featured_doctors = Doctor.objects.all()[:3]
    return render(request, "hia_app/public_home.html", {
        "departments": departments,
        "featured_doctors": featured_doctors,
    })


def doctor_list(request):
    doctors = Doctor.objects.all()
    departments = Department.objects.all()
    dept_slug = request.GET.get("department")
    if dept_slug:
        doctors = doctors.filter(department__slug=dept_slug)
    
    return render(request, "hia_app/doctors.html", {
        "doctors": doctors,
        "departments": departments,
        "current_dept": dept_slug,
    })


def nurse_list(request):
    nurses = Nurse.objects.all()
    return render(request, "hia_app/nurses.html", {
        "nurses": nurses,
    })


def login_view(request):
    if request.user.is_authenticated:
        return redirect("hia_app:dashboard")

    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")

        # Try to find user by email
        try:
            user_obj = User.objects.get(email=email)
            username = user_obj.username
        except User.DoesNotExist:
            username = email  # fallback

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            messages.success(request, "Welcome back!")
            return redirect("hia_app:dashboard")
        else:
            messages.error(request, "Invalid email or password.")

    return render(request, "hia_app/login.html")


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("hia_app:dashboard")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")
        user_type = request.POST.get("user_type", "patient")

        if not all([name, email, password, confirm]):
            messages.error(request, "Please fill in all fields.")
        elif password != confirm:
            messages.error(request, "Passwords do not match.")
        elif len(password) < 8:
            messages.error(request, "Password must be at least 8 characters.")
        elif User.objects.filter(email=email).exists():
            messages.error(request, "An account with this email already exists.")
        else:
            user = User.objects.create_user(
                username=email, email=email, password=password,
                first_name=name.split()[0],
                last_name=" ".join(name.split()[1:]) if len(name.split()) > 1 else "",
            )
            # Update user profile type
            user.profile.user_type = user_type
            user.profile.save()
            
            login(request, user)
            messages.success(request, f"Welcome to HIA Medical as a {user_type.capitalize()}!")
            return redirect("hia_app:dashboard")

    return render(request, "hia_app/signup.html")


def logout_view(request):
    logout(request)
    return redirect("hia_app:login")


# ── Dashboard & Session Views ──────────────────────────────────
@login_required
def dashboard(request):
    user_type = request.user.profile.user_type
    
    if user_type == "doctor":
        return doctor_dashboard(request)
    elif user_type == "staff":
        return staff_dashboard(request)
    
    # Patient Dashboard
    active_sessions = ChatSession.objects.filter(user=request.user, is_archived=False)
    archived_sessions = ChatSession.objects.filter(user=request.user, is_archived=True)
    appointments = Appointment.objects.filter(user=request.user).order_by("appointment_date")
    
    tracker, _ = AnalysisTracker.objects.get_or_create(user=request.user, date=date.today(), defaults={"count": 0})
    remaining = settings.ANALYSIS_DAILY_LIMIT - tracker.count

    return render(request, "hia_app/dashboard.html", {
        "active_sessions": active_sessions,
        "archived_sessions": archived_sessions,
        "appointments": appointments,
        "remaining": remaining,
        "daily_limit": settings.ANALYSIS_DAILY_LIMIT,
    })


@login_required
def doctor_dashboard(request):
    # Ensure user is a doctor
    doctor = getattr(request.user, "doctor_profile", None)
    if not doctor:
        messages.error(request, "Doctor profile not found.")
        return redirect("hia_app:public_home")

    appointments = Appointment.objects.filter(doctor=doctor).order_by("appointment_date")
    return render(request, "hia_app/doctor_dashboard.html", {
        "doctor": doctor,
        "appointments": appointments,
    })


@login_required
def staff_dashboard(request):
    appointments = Appointment.objects.all().order_by("-created_at")
    doctors = Doctor.objects.all()
    nurses = Nurse.objects.all()
    
    # Stats
    stats = {
        "total_appointments": Appointment.objects.count(),
        "pending": Appointment.objects.filter(status="pending").count(),
        "confirmed": Appointment.objects.filter(status="confirmed").count(),
        "doctors_count": doctors.count(),
    }
    
    return render(request, "hia_app/staff_dashboard.html", {
        "appointments": appointments,
        "doctors": doctors,
        "nurses": nurses,
        "stats": stats,
    })


@login_required
def new_session(request):
    session = ChatSession.objects.create(
        user=request.user,
        title=f"Analysis — {date.today().strftime('%b %d, %Y')}",
    )
    return redirect("hia_app:session_detail", session_id=session.id)


@login_required
def session_detail(request, session_id):
    # Allow the owner OR the doctor who has an appointment linked to this session
    session = get_object_or_404(ChatSession, id=session_id)
    
    is_owner = session.user == request.user
    is_assigned_doctor = False
    
    if request.user.profile.user_type == "doctor":
        doctor = getattr(request.user, "doctor_profile", None)
        if doctor:
            is_assigned_doctor = Appointment.objects.filter(session=session, doctor=doctor).exists()
    
    if not (is_owner or is_assigned_doctor):
        messages.error(request, "You do not have permission to view this session.")
        return redirect("hia_app:dashboard")

    chat_messages = session.messages.exclude(role="system")

    # Get report text from system message if exists
    system_msg = session.messages.filter(role="system", content__contains="__REPORT_TEXT__").first()
    has_report = system_msg is not None

    tracker, _ = AnalysisTracker.objects.get_or_create(user=request.user, date=date.today(), defaults={"count": 0})
    remaining = settings.ANALYSIS_DAILY_LIMIT - tracker.count

    active_sessions = ChatSession.objects.filter(user=request.user, is_archived=False)
    archived_sessions = ChatSession.objects.filter(user=request.user, is_archived=True)

    # Check if any assistant message in this session is urgent and has no appointment yet
    urgent_msg = session.messages.filter(role="assistant", is_urgent=True).last()
    needs_appointment = urgent_msg is not None and not Appointment.objects.filter(session=session).exists() and not session.is_archived

    return render(request, "hia_app/session.html", {
        "session": session,
        "chat_messages": chat_messages,
        "has_report": has_report,
        "has_analysis": session.messages.filter(role="assistant").exists(),
        "remaining": remaining,
        "daily_limit": settings.ANALYSIS_DAILY_LIMIT,
        "active_sessions": active_sessions,
        "archived_sessions": archived_sessions,
        "sample_report": SAMPLE_REPORT,
        "needs_appointment": needs_appointment,
    })


@login_required
@require_POST
def delete_session(request, session_id):
    session = get_object_or_404(ChatSession, id=session_id, user=request.user)
    session.delete()
    messages.success(request, "Session deleted.")
    return redirect("hia_app:dashboard")


# ── API Views ──────────────────────────────────────────────────
@login_required
@require_POST
def analyze_report(request):
    """Handle report upload and AI analysis."""
    session_id = request.POST.get("session_id")
    session = get_object_or_404(ChatSession, id=session_id, user=request.user)

    # Rate limit check
    tracker, _ = AnalysisTracker.objects.get_or_create(user=request.user, date=date.today(), defaults={"count": 0})
    if tracker.count >= settings.ANALYSIS_DAILY_LIMIT:
        return JsonResponse({"success": False, "error": "Daily analysis limit reached."})

    patient_name = request.POST.get("patient_name", "")
    age = request.POST.get("age", "")
    gender = request.POST.get("gender", "")
    report_source = request.POST.get("report_source", "upload")

    if not all([patient_name, age, gender]):
        return JsonResponse({"success": False, "error": "Please fill in all patient fields."})

    # Get report text
    if report_source == "sample":
        report_text = SAMPLE_REPORT
    else:
        uploaded_file = request.FILES.get("pdf_file") # Using same field name for simplicity
        if not uploaded_file:
            return JsonResponse({"success": False, "error": "No file uploaded."})
        
        # Check if it's a PDF or an Image
        filename = uploaded_file.name.lower()
        if filename.endswith('.pdf'):
            report_text, error = extract_text_from_pdf(uploaded_file)
        elif filename.endswith(('.png', '.jpg', '.jpeg', '.webp')):
            report_text, error = extract_text_from_image(uploaded_file)
        else:
            return JsonResponse({"success": False, "error": "Unsupported file format. Please upload PDF or Image (PNG, JPG)."})

        if error:
            return JsonResponse({"success": False, "error": error})

    # Save user message
    ChatMessage.objects.create(
        session=session, role="user",
        content=f"Analyzing report for patient: {patient_name}",
    )

    # Save report text as system message for RAG
    ChatMessage.objects.create(
        session=session, role="system",
        content=f"__REPORT_TEXT__\n{report_text}\n__END_REPORT_TEXT__",
    )

    # Generate analysis
    result = generate_analysis(patient_name, age, gender, report_text)

    if result["success"]:
        content = result["content"]
        needs_appointment = "[URGENT_APPOINTMENT_REQUIRED]" in content or "[APPOINTMENT_PERMISSION_REQUEST]" in content
        
        # Clean up the markers from the content
        content = content.replace("[URGENT_APPOINTMENT_REQUIRED]", "").replace("[APPOINTMENT_PERMISSION_REQUEST]", "").strip()

        if "model_used" in result:
            content += f"\n\n*Analysis generated using {result['model_used']}*"

        ChatMessage.objects.create(
            session=session, 
            role="assistant", 
            content=content,
            is_urgent=needs_appointment
        )

        # Update tracker
        tracker.count += 1
        tracker.save()

        # Update session title
        session.title = f"{patient_name}'s Report — {date.today().strftime('%b %d')}"
        session.save()

        return JsonResponse({
            "success": True, 
            "content": content,
            "needs_appointment": needs_appointment
        })
    else:
        return JsonResponse({"success": False, "error": result.get("error", "Analysis failed.")})


@login_required
@require_POST
def chat_message(request):
    """Handle follow-up chat questions."""
    data = json.loads(request.body)
    session_id = data.get("session_id")
    query = data.get("message", "").strip()

    if not query:
        return JsonResponse({"success": False, "error": "Empty message."})

    session = get_object_or_404(ChatSession, id=session_id, user=request.user)

    # Save user message
    ChatMessage.objects.create(session=session, role="user", content=query)

    # Extract report context from system message
    system_msg = session.messages.filter(role="system", content__contains="__REPORT_TEXT__").first()
    report_text = ""
    if system_msg:
        start = system_msg.content.find("__REPORT_TEXT__\n") + len("__REPORT_TEXT__\n")
        end = system_msg.content.find("\n__END_REPORT_TEXT__")
        if start > 0 and end > start:
            report_text = system_msg.content[start:end]

    # Get all messages for history
    history = session.messages.all()

    # Generate response
    response_text = get_chat_response(query, report_text, history)
    
    needs_appointment = "[BOOK_APPOINTMENT_REQUEST]" in response_text
    response_text = response_text.replace("[BOOK_APPOINTMENT_REQUEST]", "").strip()

    # Save assistant message
    ChatMessage.objects.create(
        session=session, 
        role="assistant", 
        content=response_text,
        is_urgent=needs_appointment
    )

    return JsonResponse({
        "success": True, 
        "content": response_text,
        "needs_appointment": needs_appointment
    })

@login_required
@require_POST
def book_appointment(request):
    """Handle appointment booking."""
    try:
        data = json.loads(request.body)
        session_id = data.get("session_id")
        hospital = data.get("hospital", "City General Hospital")
        date_str = data.get("date") # Expected in ISO format
        doctor_id = data.get("doctor_id")
        
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        
        doctor = None
        if doctor_id:
            doctor = Doctor.objects.filter(id=doctor_id).first()

        # Simple booking creation
        appointment = Appointment.objects.create(
            user=request.user,
            session=session,
            doctor=doctor,
            hospital_name=hospital if not doctor else f"City General - {doctor.department.name}",
            appointment_date=date_str,
            reason=f"Follow-up for report analysis: {session.title}",
            status="pending"
        )
        
        # Add a confirmation message to the chat
        doctor_info = f" with **Dr. {doctor.name}**" if doctor else ""
        ChatMessage.objects.create(
            session=session,
            role="assistant",
            content=f"✅ I've booked a tentative appointment for you{doctor_info} at **{appointment.hospital_name}** on **{date_str}**. You will receive a confirmation shortly. This session has been archived for your records."
        )

        # Archive the session
        session.is_archived = True
        session.save()

        # Send Email Notification
        try:
            subject = f"CONFIRMED: Appointment with Dr. {doctor.name if doctor else 'Specialist'}"
            message = (
                f"Hello {request.user.first_name or request.user.username},\n\n"
                f"Your medical appointment has been successfully booked and archived.\n\n"
                f"DETAILS:\n"
                f"----------------------------------\n"
                f"Hospital: {appointment.hospital_name}\n"
                f"Doctor: {doctor.name if doctor else 'To be assigned'}\n"
                f"Department: {doctor.department.name if doctor else 'General'}\n"
                f"Date & Time: {date_str}\n"
                f"Reason: Follow-up for report analysis\n"
                f"----------------------------------\n\n"
                f"Please arrive 15 minutes early. Your analysis results have been shared with the medical team.\n\n"
                f"Best regards,\nHIA (Health Insights Agent) Medical Team"
            )
            recipient_list = [request.user.email]
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipient_list)
        except Exception as mail_err:
            print(f"Mail Error: {mail_err}")

        return JsonResponse({"success": True, "message": "Appointment booked successfully!"})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})
@login_required
@require_POST
def cancel_appointment(request):
    """Handle appointment cancellation."""
    try:
        data = json.loads(request.body)
        session_id = data.get("session_id")
        
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        appointment = Appointment.objects.filter(session=session, user=request.user).first()
        
        if not appointment:
            return JsonResponse({"success": False, "error": "No appointment found for this session."})

        # Capture info for the chat message
        hospital = appointment.hospital_name
        
        # Delete the appointment
        appointment.delete()
        
        # Unarchive the session
        session.is_archived = False
        session.save()
        
        # Add cancellation message to chat
        ChatMessage.objects.create(
            session=session,
            role="assistant",
            content=f"⚠️ The appointment at **{hospital}** has been cancelled. The session is now active again if you have more questions."
        )

        return JsonResponse({"success": True, "message": "Appointment cancelled successfully!"})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})
