import { useState, useEffect } from 'react'
import './App.css'

const API_BASE = "http://localhost:8000/api"

// Reads a cookie value by name (used to grab Django's csrftoken cookie)
function getCookie(name) {
  const value = `; ${document.cookie}`
  const parts = value.split(`; ${name}=`)
  if (parts.length === 2) return parts.pop().split(';').shift()
  return null
}

// Wrapper around fetch for POST requests: attaches CSRF token + credentials automatically
async function apiPost(path, body, { blob = false } = {}) {
  const csrftoken = getCookie('csrftoken')
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrftoken || "",
    },
    body: JSON.stringify(body),
  })
  if (response.status === 429) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.error || "Too many requests. Please wait a moment.")
  }
  return blob ? { response, blob: await response.blob() } : { response, data: await response.json() }
}

// Wrapper around fetch for GET requests: includes credentials so session/auth cookies are sent
async function apiGet(path) {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "include" })
  return { response, data: await response.json() }
}

function App() {
  const [chatOpen, setChatOpen] = useState(false)
  const [chatMessages, setChatMessages] = useState([])
  const [chatInput, setChatInput] = useState("")
  const [chatLoading, setChatLoading] = useState(false)

  // Eligibility checker state
  const [courses, setCourses] = useState([])
  const [qualifications, setQualifications] = useState([])
  const [eligLoadError, setEligLoadError] = useState("")
  const [eligForm, setEligForm] = useState({
    student_name: "",
    selected_course: "",
    highest_qualification: "",
    qualification_marks: "",
    hours_per_week: "",
    sleep_hours_per_day: "",
  })
  const [eligResult, setEligResult] = useState(null)
  const [eligChecking, setEligChecking] = useState(false)
  const [downloadingReport, setDownloadingReport] = useState(false)

  // Admin dashboard state
  const [dashboardOpen, setDashboardOpen] = useState(false)
  const [dashboardData, setDashboardData] = useState(null)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [isAdminLoggedIn, setIsAdminLoggedIn] = useState(false)
  const [showLoginForm, setShowLoginForm] = useState(false)
  const [loginUsername, setLoginUsername] = useState("")
  const [loginPassword, setLoginPassword] = useState("")
  const [loginError, setLoginError] = useState("")
  const [loggingIn, setLoggingIn] = useState(false)

  const loadDashboard = async () => {
    setDashboardLoading(true)
    try {
      const { response, data } = await apiGet("/eligibility-dashboard/")
      if (response.status === 401) {
        setIsAdminLoggedIn(false)
        setShowLoginForm(true)
        setDashboardLoading(false)
        return
      }
      setDashboardData(data)
      setDashboardOpen(true)
    } catch (err) {
      console.error("Dashboard load failed", err)
    }
    setDashboardLoading(false)
  }

  const handleLogin = async () => {
    setLoggingIn(true)
    setLoginError("")
    try {
      const { data } = await apiPost("/admin-login/", { username: loginUsername, password: loginPassword })
      if (data.success) {
        setIsAdminLoggedIn(true)
        setShowLoginForm(false)
        setLoginUsername("")
        setLoginPassword("")
        setDashboardOpen(true)
        loadDashboard()
      } else {
        setLoginError(data.error || "Login failed")
      }
    } catch (err) {
      setLoginError(err.message || "Could not reach the server")
    }
    setLoggingIn(false)
  }

  const handleLogout = async () => {
    try {
      await apiPost("/admin-logout/", {})
    } catch (err) {
      console.error("Logout failed", err)
    }
    setIsAdminLoggedIn(false)
    setDashboardOpen(false)
    setDashboardData(null)
  }

  // On page load: prime the CSRF cookie first, then fetch the eligibility form fields
  useEffect(() => {
    const init = async () => {
      try {
        await fetch(`${API_BASE}/csrf/`, { credentials: "include" })
      } catch (err) {
        console.error("Could not fetch CSRF cookie", err)
      }
      try {
        const { data } = await apiGet("/eligibility-fields/")
        if (data.error) {
          setEligLoadError(data.error)
        } else {
          setCourses(data.courses || [])
          setQualifications(data.qualifications || [])
        }
      } catch (err) {
        setEligLoadError("Could not reach the backend. Is the Django server running?")
      }
    }
    init()
  }, [])

  const handleEligChange = (field, value) => {
    setEligForm({ ...eligForm, [field]: value })
  }

  const validateEligForm = () => {
    const errors = []
    if (!eligForm.student_name.trim()) errors.push("Student name is required.")
    if (!eligForm.selected_course) errors.push("Please select a course.")
    if (!eligForm.highest_qualification) errors.push("Please select your highest qualification.")

    const checkRange = (field, label, low, high) => {
      const val = eligForm[field]
      if (val === "" || val === null || val === undefined) {
        errors.push(`${label} is required.`)
        return
      }
      const num = Number(val)
      if (isNaN(num) || num < low || num > high) {
        errors.push(`${label} must be between ${low} and ${high}.`)
      }
    }
    checkRange("qualification_marks", "Qualification marks/CGPA", 0, 100)
    checkRange("hours_per_week", "Hours per week", 0, 168)
    checkRange("sleep_hours_per_day", "Sleep hours per day", 0, 24)

    return errors
  }

  const checkEligibility = async () => {
    const errors = validateEligForm()
    if (errors.length > 0) {
      setEligResult({ error: errors.join(" ") })
      return
    }

    setEligChecking(true)
    setEligResult(null)

    try {
      const { data } = await apiPost("/eligibility-predict/", eligForm)
      setEligResult(data)
    } catch (err) {
      setEligResult({ error: err.message || "Could not reach the backend. Is the Django server running?" })
    }
    setEligChecking(false)
  }

  const downloadReport = async () => {
    setDownloadingReport(true)
    try {
      const { blob } = await apiPost("/eligibility-report/", {
        ...eligForm,
        eligible: eligResult.eligible,
        confidence: eligResult.confidence,
        alternative_courses: eligResult.alternative_courses || [],
      }, { blob: true })

      const url = window.URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = `eligibility_report_${(eligForm.student_name || "student").replace(/\s+/g, "_")}_${eligForm.selected_course.replace(/\s+/g, "_")}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      console.error("Report download failed", err)
      setEligResult({ ...eligResult, error: err.message || "Could not generate the report right now." })
    }
    setDownloadingReport(false)
  }

  const sendChatMessage = async () => {
    if (!chatInput.trim() || chatLoading) return

    const newMessages = [...chatMessages, { role: "user", text: chatInput }]
    setChatMessages(newMessages)
    setChatLoading(true)
    const messageToSend = chatInput
    setChatInput("")

    try {
      const { data } = await apiPost("/copilot/", { message: messageToSend, leaderboard: [] })
      setChatMessages([...newMessages, { role: "assistant", text: data.reply }])
    } catch (err) {
      setChatMessages([...newMessages, { role: "assistant", text: err.message || "Something went wrong." }])
    }
    setChatLoading(false)
  }

  return (
    <div className="app-container">
      <div className="top-bar">
        <div className="title-block">
          <h1 className="app-title">SkillSnap</h1>
          <div className="app-subtitle">Find your fit. Start your journey.</div>
        </div>
        <button
          className="admin-btn"
          onClick={() => {
            if (isAdminLoggedIn) {
              setDashboardOpen(!dashboardOpen)
              if (!dashboardOpen) loadDashboard()
            } else {
              setShowLoginForm(!showLoginForm)
            }
          }}
        >
          {isAdminLoggedIn ? "📊 Admin Dashboard" : "🔒 Admin Login"}
        </button>
      </div>

      {showLoginForm && !isAdminLoggedIn && (
        <div style={{
          position: "absolute", top: "70px", right: "20px", zIndex: 20,
          background: "white", padding: "20px", borderRadius: "10px",
          boxShadow: "0 4px 20px rgba(0,0,0,0.15)", width: "260px"
        }}>
          <div className="field">
            <label>Username</label>
            <input type="text" value={loginUsername} onChange={(e) => setLoginUsername(e.target.value)} />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleLogin()}
            />
          </div>
          {loginError && <div className="error-box">{loginError}</div>}
          <button className="btn" onClick={handleLogin} disabled={loggingIn} style={{ width: "100%" }}>
            {loggingIn ? "Logging in..." : "Login"}
          </button>
        </div>
      )}

      {isAdminLoggedIn && dashboardOpen && dashboardData && (
        <div style={{
          position: "absolute", top: "70px", right: "20px", zIndex: 20,
          background: "white", padding: "20px", borderRadius: "10px",
          boxShadow: "0 4px 20px rgba(0,0,0,0.15)", width: "480px",
          maxHeight: "80vh", overflowY: "auto"
        }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
            <h3 style={{ fontSize: "16px", margin: 0 }}>Admin Dashboard</h3>
            <button onClick={handleLogout} style={{ border: "none", background: "#dc2626", color: "white", borderRadius: "6px", padding: "4px 10px", fontSize: "12px", cursor: "pointer" }}>
              Logout
            </button>
          </div>

          <div className="grid-2" style={{ marginBottom: "20px" }}>
            <div style={{ background: "#eef2ff", padding: "12px", borderRadius: "8px", textAlign: "center" }}>
              <div style={{ fontSize: "22px", fontWeight: 700, color: "#4f46e5" }}>{dashboardData.total_checks}</div>
              <div style={{ fontSize: "12px", color: "#6b7280" }}>Total Applicants</div>
            </div>
            <div style={{ background: "#ecfdf5", padding: "12px", borderRadius: "8px", textAlign: "center" }}>
              <div style={{ fontSize: "22px", fontWeight: 700, color: "#059669" }}>{dashboardData.eligible_count}</div>
              <div style={{ fontSize: "12px", color: "#6b7280" }}>Eligible</div>
            </div>
            <div style={{ background: "#fef2f2", padding: "12px", borderRadius: "8px", textAlign: "center" }}>
              <div style={{ fontSize: "22px", fontWeight: 700, color: "#dc2626" }}>{dashboardData.not_eligible_count}</div>
              <div style={{ fontSize: "12px", color: "#6b7280" }}>Not Eligible</div>
            </div>
            <div style={{ background: "#fffbeb", padding: "12px", borderRadius: "8px", textAlign: "center" }}>
              <div style={{ fontSize: "22px", fontWeight: 700, color: "#d97706" }}>
                {dashboardData.total_checks > 0 ? ((dashboardData.eligible_count / dashboardData.total_checks) * 100).toFixed(0) : 0}%
              </div>
              <div style={{ fontSize: "12px", color: "#6b7280" }}>Pass Rate</div>
            </div>
          </div>

          <h4 style={{ fontSize: "13px" }}>Popular Courses</h4>
          <table className="leaderboard">
            <thead><tr><th>Course</th><th>Applicants</th></tr></thead>
            <tbody>
              {dashboardData.popular_courses.map((c) => (
                <tr key={c.course}><td>{c.course}</td><td>{c.count}</td></tr>
              ))}
            </tbody>
          </table>

          <h4 style={{ fontSize: "13px", marginTop: "16px" }}>Recent Applicants</h4>
          <table className="leaderboard">
            <thead><tr><th>Date</th><th>Name</th><th>Course</th><th>Result</th><th>Confidence</th></tr></thead>
            <tbody>
              {dashboardData.recent_checks.map((c) => (
                <tr key={c.id}>
                  <td style={{ fontSize: "11px" }}>{c.created_at}</td>
                  <td>{c.student_name}</td>
                  <td>{c.selected_course}</td>
                  <td style={{ color: c.eligible === "Yes" ? "#059669" : "#dc2626", fontWeight: 600 }}>{c.eligible}</td>
                  <td>{c.confidence ? (c.confidence * 100).toFixed(1) + "%" : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="card">
        <h2>Course Eligibility Checker</h2>

        {eligLoadError && <div className="error-box">{eligLoadError}</div>}

        {!eligLoadError && (
          <>
            <div className="field">
              <label>Student Name</label>
              <input
                type="text"
                value={eligForm.student_name}
                onChange={(e) => handleEligChange("student_name", e.target.value)}
                placeholder="Enter your full name"
              />
            </div>

            <div className="field">
              <label>Select Course</label>
              <select
                value={eligForm.selected_course}
                onChange={(e) => handleEligChange("selected_course", e.target.value)}
                className="select-input"
              >
                <option value="">-- Choose a course --</option>
                {courses.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div className="grid-2">
              <div className="field">
                <label>Highest Qualification</label>
                <select
                  value={eligForm.highest_qualification}
                  onChange={(e) => handleEligChange("highest_qualification", e.target.value)}
                  className="select-input"
                >
                  <option value="">-- Select --</option>
                  {qualifications.map((q) => (
                    <option key={q} value={q}>{q}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Qualification Marks (%) or CGPA×10</label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={eligForm.qualification_marks}
                  onChange={(e) => handleEligChange("qualification_marks", e.target.value)}
                  placeholder="e.g. 78, or CGPA 8.2 -> 82"
                />
              </div>
              <div className="field">
                <label>Hours per Week Available</label>
                <input
                  type="number"
                  min="0"
                  max="168"
                  value={eligForm.hours_per_week}
                  onChange={(e) => handleEligChange("hours_per_week", e.target.value)}
                />
              </div>
              <div className="field">
                <label>Sleep Hours per Day</label>
                <input
                  type="number"
                  min="0"
                  max="24"
                  value={eligForm.sleep_hours_per_day}
                  onChange={(e) => handleEligChange("sleep_hours_per_day", e.target.value)}
                />
              </div>
            </div>

            <button
              className="btn"
              onClick={checkEligibility}
              disabled={eligChecking || !eligForm.selected_course || !eligForm.student_name}
            >
              {eligChecking ? "Checking..." : "Check Eligibility"}
            </button>

            {eligResult && !eligResult.error && (
              <div
                className="prediction-result"
                style={{
                  marginTop: "16px",
                  background: eligResult.eligible === "Yes" ? "#ecfdf5" : "#fef2f2",
                  border: eligResult.eligible === "Yes" ? "1px solid #a7f3d0" : "1px solid #fecaca"
                }}
              >
                <strong>{eligResult.eligible === "Yes" ? "✅ Eligible" : "❌ Not Eligible Yet"}</strong>
                {" "}for {eligForm.selected_course}
                {eligResult.confidence !== null && eligResult.confidence !== undefined && (
                  <> &nbsp;<strong>Confidence:</strong> {(eligResult.confidence * 100).toFixed(1)}%</>
                )}

                {eligResult.eligible !== "Yes" && eligResult.alternative_courses && eligResult.alternative_courses.length > 0 && (
                  <div style={{ marginTop: "12px", fontSize: "14px" }}>
                    <strong>You're currently eligible for:</strong>
                    <ul style={{ margin: "6px 0 0 18px" }}>
                      {eligResult.alternative_courses.map((a) => (
                        <li key={a.course}>
                          {a.course} ({(a.confidence * 100).toFixed(1)}% confidence)
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <br />
                <button
                  className="btn"
                  onClick={downloadReport}
                  disabled={downloadingReport}
                  style={{ marginTop: "10px", fontSize: "13px", padding: "6px 14px" }}
                >
                  {downloadingReport ? "Generating PDF..." : "📄 Download Report (PDF)"}
                </button>
              </div>
            )}

            {eligResult && eligResult.error && (
              <div className="error-box" style={{ marginTop: "16px" }}>{eligResult.error}</div>
            )}
          </>
        )}
      </div>

      <button
        onClick={() => setChatOpen(!chatOpen)}
        style={{
          position: "fixed", bottom: "24px", right: "24px",
          background: "#4f46e5", color: "white", border: "none",
          borderRadius: "50%", width: "56px", height: "56px",
          fontSize: "24px", cursor: "pointer", boxShadow: "0 4px 10px rgba(0,0,0,0.2)"
        }}
      >
        💬
      </button>

      {chatOpen && (
        <div style={{
          position: "fixed", bottom: "90px", right: "24px",
          width: "320px", height: "420px", background: "white",
          borderRadius: "12px", boxShadow: "0 4px 20px rgba(0,0,0,0.2)",
          display: "flex", flexDirection: "column", overflow: "hidden"
        }}>
          <div style={{ background: "#4f46e5", color: "white", padding: "12px 16px", fontWeight: 600 }}>
            SkillSnap Assistant
          </div>
          <div style={{ flex: 1, padding: "12px", overflowY: "auto", fontSize: "14px" }}>
            {chatMessages.length === 0 && (
              <p style={{ color: "#9ca3af" }}>Ask me about your model!</p>
            )}
            {chatMessages.map((m, i) => (
              <div key={i} style={{
                marginBottom: "10px",
                textAlign: m.role === "user" ? "right" : "left"
              }}>
                <span style={{
                  display: "inline-block", padding: "8px 12px", borderRadius: "10px",
                  background: m.role === "user" ? "#4f46e5" : "#f3f4f6",
                  color: m.role === "user" ? "white" : "#111827",
                  maxWidth: "80%"
                }}>
                  {m.text}
                </span>
              </div>
            ))}
            {chatLoading && <p style={{ color: "#9ca3af" }}>Thinking...</p>}
          </div>
          <div style={{ display: "flex", borderTop: "1px solid #e5e7eb" }}>
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
              placeholder="Ask a question..."
              style={{ flex: 1, border: "none", padding: "10px", fontSize: "14px" }}
            />
            <button
              onClick={sendChatMessage}
              disabled={chatLoading}
              style={{ border: "none", background: chatLoading ? "#a5a6f6" : "#4f46e5", color: "white", padding: "0 16px", cursor: chatLoading ? "not-allowed" : "pointer" }}
            >
              {chatLoading ? "..." : "Send"}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default App
