from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = "hia_app"

urlpatterns = [
    path("", views.public_home, name="public_home"),
    path("doctors/", views.doctor_list, name="doctor_list"),
    path("nurses/", views.nurse_list, name="nurse_list"),
    path("login/", views.login_view, name="login"),
    path("signup/", views.signup_view, name="signup"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("session/new/", views.new_session, name="new_session"),
    path("session/<int:session_id>/", views.session_detail, name="session_detail"),
    path("session/<int:session_id>/delete/", views.delete_session, name="delete_session"),
    path("api/analyze/", views.analyze_report, name="analyze_report"),
    path("api/chat/", views.chat_message, name="chat_message"),
    path("api/book-appointment/", views.book_appointment, name="book_appointment"),
    path("api/cancel-appointment/", views.cancel_appointment, name="cancel_appointment"),
    path("api/init/", views.init_data, name="api_init"),
    path("api/session/<int:session_id>/", views.api_session_detail, name="api_session_detail"),
    path("api/session/new/", views.api_new_session, name="api_new_session"),
    path("api/session/<int:session_id>/delete/", views.api_delete_session, name="api_delete_session"),
    
    # Password Reset
    path('password-reset/', 
         auth_views.PasswordResetView.as_view(template_name='hia_app/password_reset.html', 
                                              email_template_name='hia_app/password_reset_email.html',
                                              success_url='/password-reset/done/'), 
         name='password_reset'),
    path('password-reset/done/', 
         auth_views.PasswordResetDoneView.as_view(template_name='hia_app/password_reset_done.html'), 
         name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', 
         auth_views.PasswordResetConfirmView.as_view(template_name='hia_app/password_reset_confirm.html',
                                                     success_url='/password-reset-complete/'), 
         name='password_reset_confirm'),
    path('password-reset-complete/', 
         auth_views.PasswordResetCompleteView.as_view(template_name='hia_app/password_reset_complete.html'), 
         name='password_reset_complete'),
]
