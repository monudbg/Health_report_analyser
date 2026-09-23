from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


# OOP Concept: Inheritance
# UserProfile inherits from Django's models.Model, inheriting all ORM database functionalities (saving, querying, etc.)
class UserProfile(models.Model):
    USER_TYPES = [
        ("patient", "Patient"),
        ("doctor", "Doctor"),
        ("staff", "Working Staff"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    user_type = models.CharField(max_length=20, choices=USER_TYPES, default="patient")
    phone = models.CharField(max_length=15, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.user_type}"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()


class ChatSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    title = models.CharField(max_length=255, default="New Analysis")
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} — {self.user.username}"


class ChatMessage(models.Model):
    ROLE_CHOICES = [
        ("user", "User"),
        ("assistant", "Assistant"),
        ("system", "System"),
    ]
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    is_urgent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"[{self.role}] {self.content[:60]}..."


class AnalysisTracker(models.Model):
    """Tracks daily analysis count per user."""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(auto_now_add=True)
    count = models.IntegerField(default=0)

    class Meta:
        unique_together = ("user", "date")


class Department(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    key_features = models.TextField(help_text="Newline-separated points for hover effect", blank=True)
    icon = models.CharField(max_length=50, help_text="Font Awesome icon class", default="fa-hospital")

    def __str__(self):
        return self.name

    def get_features_list(self):
        return [f.strip() for f in self.key_features.split("\n") if f.strip()]


class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="doctor_profile", null=True, blank=True)
    name = models.CharField(max_length=255)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="doctors")
    specialization = models.CharField(max_length=255)
    bio = models.TextField()
    image = models.ImageField(upload_to="doctors/", null=True, blank=True)
    experience_years = models.IntegerField(default=0)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"Dr. {self.name} ({self.specialization})"


class Nurse(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="nurse_profile", null=True, blank=True)
    name = models.CharField(max_length=255)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="nurses")
    specialization = models.CharField(max_length=255)
    bio = models.TextField()
    image = models.ImageField(upload_to="nurses/", null=True, blank=True)

    def __str__(self):
        return f"Nurse {self.name} ({self.specialization})"


class Appointment(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="appointments")
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="appointments", null=True, blank=True)
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name="appointments")
    hospital_name = models.CharField(max_length=255, default="HIA Online Consultation")
    appointment_date = models.DateTimeField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-appointment_date"]

    def __str__(self):
        return f"Appointment for {self.user.username} with {self.doctor.name if self.doctor else self.hospital_name} on {self.appointment_date}"
