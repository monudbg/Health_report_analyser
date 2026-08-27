import React, { useState, useEffect, useRef } from 'react';
import './App.css';

function App() {
  const [user, setUser] = useState(window.USER || null);
  const [sessions, setSessions] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [remaining, setRemaining] = useState(window.REMAINING || 15);
  const [dailyLimit, setDailyLimit] = useState(window.DAILY_LIMIT || 15);
  
  const [selectedSession, setSelectedSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [activeTab, setActiveTab] = useState('dashboard'); // 'dashboard', 'doctors'
  
  // Form states for new analysis
  const [patientName, setPatientName] = useState('');
  const [patientAge, setPatientAge] = useState('');
  const [patientGender, setPatientGender] = useState('male');
  const [reportSource, setReportSource] = useState('upload'); // 'upload', 'sample'
  const [selectedFile, setSelectedFile] = useState(null);
  
  // Loading & UI States
  const [loading, setLoading] = useState(true);
  const [submittingAnalysis, setSubmittingAnalysis] = useState(false);
  const [sendingMessage, setSendingMessage] = useState(false);
  const [chatInput, setChatInput] = useState('');
  const [showBookingModal, setShowBookingModal] = useState(false);
  const [bookingDoctor, setBookingDoctor] = useState('');
  const [bookingDate, setBookingDate] = useState('');
  const [bookingHospital, setBookingHospital] = useState('City General Hospital');
  const [bookingLoading, setBookingLoading] = useState(false);
  
  const messagesEndRef = useRef(null);

  // Fetch initial data
  const fetchInitData = async () => {
    try {
      const response = await fetch('/api/init/', {
        headers: {
          'X-CSRFToken': window.CSRF_TOKEN,
        },
      });
      const data = await response.json();
      if (data.success) {
        setSessions(data.sessions);
        setAppointments(data.appointments);
        setDoctors(data.doctors);
        setDepartments(data.departments);
        setRemaining(data.remaining);
        setDailyLimit(data.daily_limit);
        if (data.user) {
          setUser(data.user);
        }
      }
    } catch (error) {
      console.error('Error fetching init data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInitData();
  }, []);

  // Fetch session messages
  const selectSession = async (session) => {
    setSelectedSession(session);
    setLoading(true);
    try {
      const response = await fetch(`/api/session/${session.id}/`, {
        headers: {
          'X-CSRFToken': window.CSRF_TOKEN,
        },
      });
      const data = await response.json();
      if (data.success) {
        setMessages(data.messages);
        // Refresh session metadata if needed
        setSelectedSession(prev => ({
          ...prev,
          is_archived: data.session.is_archived,
          needs_appointment: data.session.needs_appointment,
          has_report: data.session.has_report,
        }));
      }
    } catch (error) {
      console.error('Error fetching session detail:', error);
    } finally {
      setLoading(false);
    }
  };

  // Scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Create new session
  const handleNewSession = async () => {
    try {
      const response = await fetch('/api/session/new/', {
        method: 'POST',
        headers: {
          'X-CSRFToken': window.CSRF_TOKEN,
        },
      });
      const data = await response.json();
      if (data.success) {
        setSessions([data.session, ...sessions]);
        selectSession(data.session);
      }
    } catch (error) {
      console.error('Error creating session:', error);
    }
  };

  // Delete session
  const handleDeleteSession = async (e, sessionId) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this session?')) return;
    try {
      const response = await fetch(`/api/session/${sessionId}/delete/`, {
        method: 'POST',
        headers: {
          'X-CSRFToken': window.CSRF_TOKEN,
        },
      });
      const data = await response.json();
      if (data.success) {
        setSessions(sessions.filter(s => s.id !== sessionId));
        if (selectedSession?.id === sessionId) {
          setSelectedSession(null);
          setMessages([]);
        }
      }
    } catch (error) {
      console.error('Error deleting session:', error);
    }
  };

  // Handle file selection
  const handleFileChange = (e) => {
    setSelectedFile(e.target.files[0]);
  };

  // Submit report for analysis
  const handleAnalyze = async (e) => {
    e.preventDefault();
    if (!patientName || !patientAge || !patientGender) {
      alert('Please fill in all patient details.');
      return;
    }
    if (reportSource === 'upload' && !selectedFile) {
      alert('Please select a PDF or Image file.');
      return;
    }

    setSubmittingAnalysis(true);
    const formData = new FormData();
    formData.append('session_id', selectedSession.id);
    formData.append('patient_name', patientName);
    formData.append('age', patientAge);
    formData.append('gender', patientGender);
    formData.append('report_source', reportSource);
    if (reportSource === 'upload' && selectedFile) {
      formData.append('pdf_file', selectedFile);
    }

    try {
      const response = await fetch('/api/analyze/', {
        method: 'POST',
        headers: {
          'X-CSRFToken': window.CSRF_TOKEN,
        },
        body: formData,
      });
      const data = await response.json();
      if (data.success) {
        // Fetch updated session and messages
        await selectSession(selectedSession);
        // Refresh limits
        fetchInitData();
      } else {
        alert(data.error || 'Analysis failed.');
      }
    } catch (error) {
      console.error('Error analyzing report:', error);
      alert('Error connecting to server.');
    } finally {
      setSubmittingAnalysis(false);
    }
  };

  // Send chat message
  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!chatInput.trim() || sendingMessage) return;

    const userMessageText = chatInput;
    setChatInput('');
    setSendingMessage(true);

    // Optimistically add user message to UI
    const tempUserMsg = { id: Date.now(), role: 'user', content: userMessageText };
    setMessages(prev => [...prev, tempUserMsg]);

    try {
      const response = await fetch('/api/chat/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.CSRF_TOKEN,
        },
        body: JSON.stringify({
          session_id: selectedSession.id,
          message: userMessageText,
        }),
      });
      const data = await response.json();
      if (data.success) {
        setMessages(prev => [...prev, {
          id: Date.now() + 1,
          role: 'assistant',
          content: data.content,
          is_urgent: data.needs_appointment
        }]);
        // Update selection if needs appointment
        setSelectedSession(prev => ({
          ...prev,
          needs_appointment: data.needs_appointment
        }));
      } else {
        alert(data.error || 'Message sending failed.');
      }
    } catch (error) {
      console.error('Error sending message:', error);
    } finally {
      setSendingMessage(false);
    }
  };

  // Book appointment
  const handleBookAppointment = async (e) => {
    e.preventDefault();
    if (!bookingDate) {
      alert('Please select a date and time.');
      return;
    }

    setBookingLoading(true);
    try {
      const response = await fetch('/api/book-appointment/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.CSRF_TOKEN,
        },
        body: JSON.stringify({
          session_id: selectedSession.id,
          doctor_id: bookingDoctor || null,
          hospital: bookingHospital,
          date: bookingDate,
        }),
      });
      const data = await response.json();
      if (data.success) {
        setShowBookingModal(false);
        // Refresh data
        await selectSession(selectedSession);
        fetchInitData();
      } else {
        alert(data.error || 'Booking failed.');
      }
    } catch (error) {
      console.error('Error booking appointment:', error);
    } finally {
      setBookingLoading(false);
    }
  };

  // Cancel appointment
  const handleCancelAppointment = async (sessionId) => {
    if (!confirm('Are you sure you want to cancel this appointment booking?')) return;
    try {
      const response = await fetch('/api/cancel-appointment/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.CSRF_TOKEN,
        },
        body: JSON.stringify({
          session_id: sessionId,
        }),
      });
      const data = await response.json();
      if (data.success) {
        if (selectedSession?.id === sessionId) {
          await selectSession(selectedSession);
        }
        fetchInitData();
      } else {
        alert(data.error || 'Cancellation failed.');
      }
    } catch (error) {
      console.error('Error cancelling appointment:', error);
    }
  };

  const handleLogout = () => {
    window.location.href = '/logout/';
  };

  return (
    <div className="hia-container">
      {/* Sidebar */}
      <aside className="hia-sidebar">
        <div className="sidebar-brand-container">
          <div className="sidebar-logo">🩺</div>
          <span className="brand-text">HIA Medical</span>
        </div>

        <button className="btn btn-accent btn-new-session" onClick={handleNewSession}>
          <span className="btn-icon">+</span> New Session
        </button>

        <div className="limit-card">
          <div className="limit-title">Daily Analyses</div>
          <div className="limit-counter">
            <span className="count-remaining">{remaining}</span>
            <span className="count-divider">/</span>
            <span className="count-total">{dailyLimit}</span>
          </div>
          <div className="limit-progressbar">
            <div 
              className="limit-progress-fill" 
              style={{ width: `${(remaining / dailyLimit) * 100}%` }}
            ></div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <button 
            className={`nav-item ${activeTab === 'dashboard' && !selectedSession ? 'nav-item-active' : ''}`}
            onClick={() => {
              setSelectedSession(null);
              setActiveTab('dashboard');
            }}
          >
            📊 Dashboard Home
          </button>
          <button 
            className={`nav-item ${activeTab === 'doctors' ? 'nav-item-active' : ''}`}
            onClick={() => {
              setSelectedSession(null);
              setActiveTab('doctors');
            }}
          >
            👨‍⚕️ Medical Specialists
          </button>
        </nav>

        <div className="sessions-section-title">Active Analyses</div>
        <div className="sessions-list">
          {sessions.filter(s => !s.is_archived).map(s => (
            <div 
              key={s.id} 
              className={`session-card ${selectedSession?.id === s.id ? 'session-card-active' : ''}`}
              onClick={() => selectSession(s)}
            >
              <span className="session-icon">📝</span>
              <span className="session-title-text">{s.title}</span>
              <button 
                className="btn-delete-session" 
                onClick={(e) => handleDeleteSession(e, s.id)}
                title="Delete session"
              >
                🗑️
              </button>
            </div>
          ))}
        </div>

        <div className="sessions-section-title">Archived (Booked)</div>
        <div className="sessions-list">
          {sessions.filter(s => s.is_archived).map(s => (
            <div 
              key={s.id} 
              className={`session-card session-card-archived ${selectedSession?.id === s.id ? 'session-card-active' : ''}`}
              onClick={() => selectSession(s)}
            >
              <span className="session-icon">✅</span>
              <span className="session-title-text">{s.title}</span>
              <button 
                className="btn-delete-session" 
                onClick={(e) => handleDeleteSession(e, s.id)}
                title="Delete session"
              >
                🗑️
              </button>
            </div>
          ))}
        </div>

        <div className="sidebar-footer">
          <div className="user-profile-badge">
            <div className="user-avatar">
              {user?.first_name?.charAt(0) || user?.username?.charAt(0) || 'U'}
            </div>
            <div className="user-info">
              <div className="user-name">{user?.first_name ? `${user.first_name} ${user.last_name || ''}` : user?.username}</div>
              <div className="user-role">{user?.user_type?.toUpperCase() || 'PATIENT'}</div>
            </div>
          </div>
          <button className="btn btn-outline btn-logout" onClick={handleLogout}>
            Logout ➡️
          </button>
        </div>
      </aside>

      {/* Main View Area */}
      <main className="hia-main">
        {loading ? (
          <div className="view-loading-state">
            <div className="spinner"></div>
            <p>Loading medical portal...</p>
          </div>
        ) : !selectedSession ? (
          // Tab 1: Dashboard Home
          activeTab === 'dashboard' ? (
            <div className="dashboard-view animate-fade-in">
              <header className="main-header">
                <h1>Welcome back, {user?.first_name || user?.username} 🩺</h1>
                <p>Monitor your diagnostic reports, consult virtual specialists, and schedule appointments.</p>
              </header>

              <div className="dashboard-grid">
                {/* Panel 1: Fast stats */}
                <div className="dashboard-stats-row">
                  <div className="stat-box">
                    <span className="stat-icon">📂</span>
                    <div className="stat-content">
                      <div className="stat-val">{sessions.length}</div>
                      <div className="stat-label">Total Sessions</div>
                    </div>
                  </div>
                  <div className="stat-box">
                    <span className="stat-icon">📅</span>
                    <div className="stat-content">
                      <div className="stat-val">{appointments.length}</div>
                      <div className="stat-label">Appointments</div>
                    </div>
                  </div>
                  <div className="stat-box">
                    <span className="stat-icon">🕒</span>
                    <div className="stat-content">
                      <div className="stat-val">{remaining}</div>
                      <div className="stat-label">Analyses Left Today</div>
                    </div>
                  </div>
                </div>

                {/* Panel 2: Scheduled Appointments */}
                <div className="glass-panel appointments-panel">
                  <h2>📅 Your Scheduled Consultations</h2>
                  {appointments.length === 0 ? (
                    <div className="empty-state">
                      <p>No upcoming doctor appointments scheduled.</p>
                      <button className="btn btn-accent btn-sm" onClick={handleNewSession}>
                        Start Report Analysis to Book
                      </button>
                    </div>
                  ) : (
                    <div className="appointments-list">
                      {appointments.map(appt => (
                        <div key={appt.id} className="appointment-row">
                          <div className="appt-meta">
                            <span className="appt-date-badge">
                              {new Date(appt.appointment_date).toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute:'2-digit'})}
                            </span>
                            <span className={`status-pill status-${appt.status}`}>
                              {appt.status}
                            </span>
                          </div>
                          <div className="appt-details">
                            <h3>{appt.doctor_name ? `Dr. ${appt.doctor_name}` : 'Specialist Consultant'}</h3>
                            {appt.doctor_specialization && <p className="doc-spec">{appt.doctor_specialization}</p>}
                            <p className="appt-location">🏢 {appt.hospital_name}</p>
                          </div>
                          <button 
                            className="btn btn-danger btn-sm"
                            onClick={() => handleCancelAppointment(appt.session_id)}
                          >
                            Cancel
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Panel 3: Quick Start Guide */}
                <div className="glass-panel guide-panel">
                  <h2>🚀 Fast Diagnostics Pathway</h2>
                  <ol className="pathway-steps">
                    <li>Click <strong>+ New Session</strong> in the sidebar.</li>
                    <li>Upload your clinical laboratory blood test PDF or image.</li>
                    <li>Fill in the metadata (Patient Name, Age, Gender).</li>
                    <li>Receive a complete specialist evaluation with highlighted risk flags instantly.</li>
                    <li>Ask follow-up questions and book a specialist consultation directly.</li>
                  </ol>
                </div>
              </div>
            </div>
          ) : (
            // Tab 2: Medical Specialists list
            <div className="doctors-view animate-fade-in">
              <header className="main-header">
                <h1>Our Clinical Team</h1>
                <p>Consult with highly qualified pathology, hematology, and internal medicine specialists.</p>
              </header>

              <div className="departments-grid">
                {departments.map(dept => (
                  <div key={dept.id} className="dept-section">
                    <h2 className="dept-title">
                      <span className="dept-icon">{dept.name.includes('Heart') ? '❤️' : dept.name.includes('Cancer') ? '🎗️' : '🩺'}</span>
                      {dept.name}
                    </h2>
                    <p className="dept-desc">{dept.description}</p>
                    <div className="doctors-row">
                      {doctors.filter(d => d.department_id === dept.id).map(doc => (
                        <div key={doc.id} className="doctor-card-premium">
                          <div className="doc-avatar-large">
                            {doc.name.charAt(0)}
                          </div>
                          <h3>Dr. {doc.name}</h3>
                          <div className="doc-spec-badge">{doc.specialization}</div>
                          <p className="doc-exp">💼 {doc.experience_years} Years Experience</p>
                          <p className="doc-bio-text">{doc.bio}</p>
                          <button 
                            className="btn btn-primary btn-sm btn-full"
                            onClick={() => {
                              setSelectedSession(null);
                              handleNewSession(); // Start new session to run report check first
                            }}
                          >
                            Consult Doctor
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )
        ) : (
          // View 3: Active Chat Session
          <div className="chat-view animate-fade-in">
            <header className="chat-header">
              <div className="chat-title-group">
                <button className="btn-back-dashboard" onClick={() => setSelectedSession(null)}>
                  ⬅️ Back
                </button>
                <h2>{selectedSession.title}</h2>
              </div>
              {selectedSession.is_archived && (
                <div className="session-archived-banner">
                  <span>✅ Booking confirmed. This diagnostic session is archived for doctor review.</span>
                  <button className="btn-cancel-link" onClick={() => handleCancelAppointment(selectedSession.id)}>
                    Cancel Consultation
                  </button>
                </div>
              )}
            </header>

            {/* Content Area */}
            <div className="chat-content-container">
              {!selectedSession.has_report && !submittingAnalysis ? (
                // Setup / Upload view
                <div className="analysis-upload-panel glass-panel">
                  <h2>📄 Upload Lab Diagnostic Report</h2>
                  <form onSubmit={handleAnalyze} className="analysis-setup-form">
                    <div className="form-source-row">
                      <label className="radio-option">
                        <input 
                          type="radio" 
                          name="source" 
                          checked={reportSource === 'upload'} 
                          onChange={() => setReportSource('upload')}
                        />
                        <span>Upload PDF/Image</span>
                      </label>
                      <label className="radio-option">
                        <input 
                          type="radio" 
                          name="source" 
                          checked={reportSource === 'sample'} 
                          onChange={() => setReportSource('sample')}
                        />
                        <span>Use Sample CBC Report</span>
                      </label>
                    </div>

                    {reportSource === 'upload' && (
                      <div className="form-group upload-dropzone">
                        <label htmlFor="file-input-field" className="dropzone-label">
                          📁 Select Medical Report File
                          <span className="file-formats">Supports PDF, PNG, JPG (Max 20MB)</span>
                        </label>
                        <input 
                          type="file" 
                          id="file-input-field" 
                          accept=".pdf,.png,.jpg,.jpeg" 
                          onChange={handleFileChange}
                          className="file-field"
                        />
                        {selectedFile && <div className="selected-filename">Selected: {selectedFile.name}</div>}
                      </div>
                    )}

                    <div className="form-metadata-row">
                      <div className="form-group">
                        <label>Patient Full Name</label>
                        <input 
                          type="text" 
                          value={patientName} 
                          onChange={(e) => setPatientName(e.target.value)} 
                          placeholder="e.g., Jane Doe"
                          required
                        />
                      </div>
                      <div className="form-group">
                        <label>Age</label>
                        <input 
                          type="number" 
                          value={patientAge} 
                          onChange={(e) => setPatientAge(e.target.value)} 
                          placeholder="e.g., 34"
                          required
                        />
                      </div>
                      <div className="form-group">
                        <label>Gender</label>
                        <select value={patientGender} onChange={(e) => setPatientGender(e.target.value)}>
                          <option value="male">Male</option>
                          <option value="female">Female</option>
                          <option value="other">Other</option>
                        </select>
                      </div>
                    </div>

                    <button className="btn btn-accent btn-full btn-submit-analysis" type="submit">
                      🔍 Initialize AI Specialist Diagnostic
                    </button>
                  </form>
                </div>
              ) : submittingAnalysis ? (
                <div className="analysis-progress-panel glass-panel">
                  <div className="ai-brain-pulse">🧬</div>
                  <h2>Analyzing Clinical Markers...</h2>
                  <div className="progress-steps-log">
                    <p className="step-done">✔ Extracting structural text and tables via PDFPlumber</p>
                    <p className="step-active">⚡ Running cascade models on Groq (Llama-3.3-70B)</p>
                    <p className="step-pending">⏳ Constructing clinical pathology summary</p>
                  </div>
                </div>
              ) : (
                // Chat conversation screen
                <div className="chat-conversation-container">
                  <div className="messages-scroller">
                    {messages.map(msg => (
                      <div key={msg.id} className={`message-bubble ${msg.role === 'user' ? 'msg-user' : 'msg-assistant'}`}>
                        <div className="msg-avatar">{msg.role === 'user' ? '👤' : '🩺'}</div>
                        <div className="msg-body">
                          <div className="msg-header">
                            <span className="msg-author">{msg.role === 'user' ? 'You' : 'Clinical Pathology Specialist (AI)'}</span>
                          </div>
                          <div className="msg-text">
                            {msg.content.split('\n').map((line, idx) => (
                              <p key={idx}>{line}</p>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                    {sendingMessage && (
                      <div className="message-bubble msg-assistant msg-typing">
                        <div className="msg-avatar">🩺</div>
                        <div className="msg-body">
                          <div className="typing-dots">
                            <span></span><span></span><span></span>
                          </div>
                        </div>
                      </div>
                    )}
                    <div ref={messagesEndRef} />
                  </div>

                  {/* Context and Booking panel */}
                  {selectedSession.needs_appointment && !selectedSession.is_archived && (
                    <div className="urgency-warning-box animate-pulse">
                      <div className="warning-icon">⚠️</div>
                      <div className="warning-content">
                        <h3>Clinical Attention Advised</h3>
                        <p>The diagnostic assistant flagged anomalies in your lab report. We strongly recommend booking a priority specialist consultation.</p>
                        <button 
                          className="btn btn-accent btn-sm"
                          onClick={() => {
                            // Set default doctor and open modal
                            if (doctors.length > 0) {
                              setBookingDoctor(doctors[0].id);
                            }
                            setShowBookingModal(true);
                          }}
                        >
                          📅 Schedule Consultation Now
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Input area */}
                  {!selectedSession.is_archived && (
                    <form onSubmit={handleSendMessage} className="chat-input-bar">
                      <input 
                        type="text" 
                        value={chatInput} 
                        onChange={(e) => setChatInput(e.target.value)} 
                        placeholder="Ask follow-up questions about specific values or medical terminology..."
                        disabled={sendingMessage}
                      />
                      <button className="btn btn-primary btn-send" type="submit" disabled={sendingMessage || !chatInput.trim()}>
                        Send ➔
                      </button>
                    </form>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Booking Modal */}
      {showBookingModal && (
        <div className="modal-backdrop">
          <div className="modal-content glass-panel animate-scale-up">
            <div className="modal-header">
              <h2>📅 Book Specialist Appointment</h2>
              <button className="btn-close-modal" onClick={() => setShowBookingModal(false)}>✕</button>
            </div>
            <form onSubmit={handleBookAppointment} className="booking-modal-form">
              <div className="form-group">
                <label>Select Specialist</label>
                <select 
                  value={bookingDoctor} 
                  onChange={(e) => setBookingDoctor(e.target.value)}
                  required
                >
                  <option value="">-- Select Specialist --</option>
                  {doctors.map(doc => (
                    <option key={doc.id} value={doc.id}>
                      Dr. {doc.name} ({doc.specialization}) - {doc.department_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label>Consultation Facility / Clinic</label>
                <input 
                  type="text" 
                  value={bookingHospital} 
                  onChange={(e) => setBookingHospital(e.target.value)}
                  placeholder="e.g. City General Pathology Unit"
                  required
                />
              </div>

              <div className="form-group">
                <label>Date & Time</label>
                <input 
                  type="datetime-local" 
                  value={bookingDate} 
                  onChange={(e) => setBookingDate(e.target.value)}
                  required
                />
              </div>

              <div className="modal-actions-row">
                <button className="btn btn-outline" type="button" onClick={() => setShowBookingModal(false)}>
                  Cancel
                </button>
                <button className="btn btn-accent" type="submit" disabled={bookingLoading}>
                  {bookingLoading ? 'Processing...' : 'Confirm Appointment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
