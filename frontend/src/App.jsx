import {
  BarChart3,
  Bot,
  CheckCircle2,
  Clock3,
  Copy,
  Database,
  FileText,
  History,
  Lock,
  LogOut,
  Mail,
  MessageSquareText,
  Search,
  Send,
  Shield,
  Sparkles,
  UploadCloud,
  User
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import ChatWorkspace from "./ChatWorkspace";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function apiUrl(path) {
  if (!path) return "";
  return path.startsWith("http") ? path : `${API_BASE}${path}`;
}

async function fetchJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new Error(`Cannot reach the RAG AI backend at ${API_BASE}. Start the FastAPI server and try again.`);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || data.message || "Request failed");
  }
  return data;
}

function AuthPage({ onLogin }) {
  const canvasRef = useRef(null);
  const [tab, setTab] = useState("login");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [login, setLogin] = useState({ email: "", password: "" });
  const [signup, setSignup] = useState({ full_name: "", email: "", password: "", confirm: "" });

  const strength = useMemo(() => {
    const p = signup.password;
    return [p.length >= 8, /[A-Z]/.test(p), /\d/.test(p), /[^A-Za-z0-9]/.test(p)].filter(Boolean).length;
  }, [signup.password]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    const ctx = canvas.getContext("2d");
    let animationFrame = 0;
    let width = 0;
    let height = 0;
    let nodes = [];
    let waveDots = [];
    const mouse = { x: -9999, y: -9999, active: false };
    const random = (min, max) => min + Math.random() * (max - min);

    function createNode() {
      return {
        x: random(0, width),
        y: random(0, height),
        vx: random(-0.22, 0.22),
        vy: random(-0.22, 0.22),
        radius: random(1.3, 2.8),
        orange: Math.random() < 0.18,
        pulse: random(0, Math.PI * 2)
      };
    }

    function createWaveDots() {
      const dots = [];
      const count = Math.max(90, Math.floor(width / 14));
      for (let i = 0; i < count; i += 1) {
        dots.push({
          t: i / count,
          layer: random(-1, 1),
          size: random(1.2, 2.5),
          offset: random(-18, 18),
          speed: random(0.001, 0.003)
        });
      }
      return dots;
    }

    function resize() {
      width = canvas.offsetWidth;
      height = canvas.offsetHeight;
      canvas.width = width * window.devicePixelRatio;
      canvas.height = height * window.devicePixelRatio;
      ctx.setTransform(window.devicePixelRatio, 0, 0, window.devicePixelRatio, 0, 0);
      nodes = Array.from({ length: Math.max(42, Math.floor(width / 22)) }, createNode);
      waveDots = createWaveDots();
    }

    function drawWave(time) {
      ctx.save();
      ctx.translate(width * 0.08, height * 0.55);
      ctx.rotate(-0.12);
      for (const dot of waveDots) {
        const x = dot.t * width * 0.82;
        const curve = Math.sin(dot.t * Math.PI * 2.35 + time * dot.speed) * 44;
        const y = curve + dot.layer * 52 + dot.offset;
        const alpha = 0.3 + Math.sin(time * 0.002 + dot.t * 7) * 0.18;
        ctx.beginPath();
        ctx.fillStyle = `rgba(39, 214, 255, ${Math.max(0.12, alpha)})`;
        ctx.shadowColor = "rgba(39, 214, 255, 0.9)";
        ctx.shadowBlur = 12;
        ctx.arc(x, y, dot.size, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    function draw(time) {
      ctx.clearRect(0, 0, width, height);
      const glow = ctx.createRadialGradient(width * 0.18, height * 0.78, 20, width * 0.18, height * 0.78, width * 0.48);
      glow.addColorStop(0, "rgba(32, 213, 255, 0.22)");
      glow.addColorStop(1, "rgba(32, 213, 255, 0)");
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, width, height);

      drawWave(time);

      for (let i = 0; i < nodes.length; i += 1) {
        const node = nodes[i];
        node.x += node.vx;
        node.y += node.vy;
        node.pulse += 0.03;
        if (node.x < -30) node.x = width + 30;
        if (node.x > width + 30) node.x = -30;
        if (node.y < -30) node.y = height + 30;
        if (node.y > height + 30) node.y = -30;

        for (let j = i + 1; j < nodes.length; j += 1) {
          const other = nodes[j];
          const dx = node.x - other.x;
          const dy = node.y - other.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 145) {
            ctx.strokeStyle = `rgba(65, 178, 255, ${(1 - dist / 145) * 0.28})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(node.x, node.y);
            ctx.lineTo(other.x, other.y);
            ctx.stroke();
          }
        }

        if (mouse.active) {
          const dx = node.x - mouse.x;
          const dy = node.y - mouse.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 180) {
            ctx.strokeStyle = `rgba(255, 156, 103, ${(1 - dist / 180) * 0.45})`;
            ctx.beginPath();
            ctx.moveTo(node.x, node.y);
            ctx.lineTo(mouse.x, mouse.y);
            ctx.stroke();
          }
        }

        ctx.beginPath();
        ctx.fillStyle = node.orange ? "rgba(255, 156, 103, 0.92)" : "rgba(35, 201, 255, 0.78)";
        ctx.shadowColor = node.orange ? "rgba(255, 156, 103, 0.9)" : "rgba(35, 201, 255, 0.7)";
        ctx.shadowBlur = 13;
        ctx.arc(node.x, node.y, node.radius + Math.sin(node.pulse) * 0.45, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.shadowBlur = 0;
      animationFrame = requestAnimationFrame(draw);
    }

    function handleMouseMove(event) {
      const rect = canvas.getBoundingClientRect();
      mouse.x = event.clientX - rect.left;
      mouse.y = event.clientY - rect.top;
      mouse.active = true;
    }

    function handleMouseLeave() {
      mouse.active = false;
    }

    resize();
    animationFrame = requestAnimationFrame(draw);
    window.addEventListener("resize", resize);
    canvas.addEventListener("mousemove", handleMouseMove);
    canvas.addEventListener("mouseleave", handleMouseLeave);

    return () => {
      cancelAnimationFrame(animationFrame);
      window.removeEventListener("resize", resize);
      canvas.removeEventListener("mousemove", handleMouseMove);
      canvas.removeEventListener("mouseleave", handleMouseLeave);
    };
  }, []);

  async function submitLogin(event) {
    event.preventDefault();
    setLoading(true);
    setMessage("");
    try {
      const data = await fetchJson("/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(login)
      });
      localStorage.setItem("ragUser", JSON.stringify(data.user));
      setMessage("Login successful.");
      setTimeout(() => onLogin(data.user), 400);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function submitSignup(event) {
    event.preventDefault();
    setLoading(true);
    setMessage("");
    try {
      if (signup.password !== signup.confirm) {
        throw new Error("Password and confirm password do not match.");
      }
      await fetchJson("/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: signup.full_name, email: signup.email, password: signup.password })
      });
      setMessage("Account created. Please login now.");
      setTab("login");
      setLogin({ email: signup.email, password: "" });
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-preview-shell">
      <canvas ref={canvasRef} className="particles-canvas" aria-hidden="true" />
      <div className="floating-shapes" aria-hidden="true">
        <span /><span /><span /><span />
      </div>

      <nav className="auth-landing-nav">
        <a className="nav-brand" href="#home"><span>AI</span>RAG AI</a>
        <div>
          <a href="#about">About</a>
          <a href="#features">Features</a>
          <a href="#learn">Learn</a>
        </div>
      </nav>

      <section id="home" className="auth-hero-wrap">
      <section className="auth-preview-grid">
        <div className="auth-brand-card">
          <div className="soft-orbit orbit-one" />
          <div className="soft-orbit orbit-two" />
          <div className="brand-topline">
            <div className="brand-mark">AI</div>
            <h1>RAG <span>AI</span></h1>
          </div>
          <h2>RAG AI</h2>
          <p>Intelligent Document Question Answering using LangChain and FAISS</p>
          <ul className="auth-feature-list">
            <li><MessageSquareText size={18} />Intelligent Document Q&A</li>
            <li><Search size={18} />Semantic Search with FAISS</li>
            <li><Sparkles size={18} />AI Agentic Workflow (LangChain)</li>
            <li><Shield size={18} />Secure Data Access</li>
          </ul>
          <div className="auth-system-status"><span />system.online // ready to reason</div>
        </div>

        <div className="auth-preview-card">
          <div className="auth-toggle-head">
            <h2>{tab === "login" ? "Welcome Back!" : "Create Your Account"}</h2>
            <div className="auth-toggle">
              <button type="button" className={tab === "login" ? "active" : ""} onClick={() => setTab("login")}>LOGIN</button>
              <button type="button" className={`switch ${tab === "signup" ? "signup" : ""}`} onClick={() => setTab(tab === "login" ? "signup" : "login")} aria-label="Switch login signup">
                <span />
              </button>
              <button type="button" className={tab === "signup" ? "active" : ""} onClick={() => setTab("signup")}>SIGNUP</button>
            </div>
          </div>

          {tab === "login" ? (
            <form className="auth-preview-form" onSubmit={submitLogin}>
              <h3>LOGIN</h3>
              <div className="auth-field">
                <Mail size={18} />
                <input type="email" placeholder="Work Email" value={login.email} onChange={(e) => setLogin({ ...login, email: e.target.value })} required />
              </div>
              <div className="auth-field">
                <Lock size={18} />
                <input type="password" placeholder="Password" value={login.password} onChange={(e) => setLogin({ ...login, password: e.target.value })} required />
                <button type="button">Forgot Password?</button>
              </div>
              <div className="auth-row">
                <label className="remember"><input type="checkbox" />Remember Me</label>
              </div>
              <button className="auth-submit" disabled={loading}>{loading ? <span className="mini-spinner" /> : <Send size={16} />}{loading ? "CHECKING" : "LOGIN"}</button>
              <p className="auth-switch-text">New to RAG AI? <button type="button" onClick={() => setTab("signup")}>Sign Up</button></p>
            </form>
          ) : (
            <form className="auth-preview-form" onSubmit={submitSignup}>
              <h3>SIGNUP</h3>
              <div className="auth-field">
                <User size={18} />
                <input placeholder="Full Name" value={signup.full_name} onChange={(e) => setSignup({ ...signup, full_name: e.target.value })} required />
              </div>
              <div className="auth-field">
                <Mail size={18} />
                <input type="email" placeholder="Work Email" value={signup.email} onChange={(e) => setSignup({ ...signup, email: e.target.value })} required />
              </div>
              <div className="auth-field">
                <Lock size={18} />
                <input type="password" placeholder="Create Password" value={signup.password} onChange={(e) => setSignup({ ...signup, password: e.target.value })} required />
              </div>
              <div className="strength auth-strength">{[0, 1, 2, 3].map((n) => <span key={n} className={n < strength ? "ok" : ""} />)}</div>
              <div className="auth-field">
                <Lock size={18} />
                <input type="password" placeholder="Confirm Password" value={signup.confirm} onChange={(e) => setSignup({ ...signup, confirm: e.target.value })} required />
              </div>
              <button className="auth-submit" disabled={loading}>{loading ? <span className="mini-spinner" /> : <Shield size={16} />}{loading ? "CREATING" : "SIGN UP"}</button>
              <p className="auth-switch-text">Already have an account? <button type="button" onClick={() => setTab("login")}>Login</button></p>
            </form>
          )}

          {message && <p className={message.toLowerCase().includes("success") || message.toLowerCase().includes("created") ? "success auth-message" : "error auth-message"}>{message}</p>}
        </div>
      </section>
      </section>

      <section id="about" className="auth-info-section">
        <span className="section-kicker">About</span>
        <h2>Document intelligence for research and study</h2>
        <p>
          This system lets users upload PDF or TXT files, search them using semantic retrieval, and generate answers grounded in the uploaded document content.
          It is useful for research papers, reports, resumes, medical papers, legal files, manuals and academic notes.
        </p>
      </section>

      <section id="features" className="auth-info-section auth-info-grid">
        <div className="info-card">
          <FileText size={24} />
          <h3>Document Upload</h3>
          <p>Upload PDF and TXT files, extract text, split content into chunks and store file details.</p>
        </div>
        <div className="info-card">
          <Database size={24} />
          <h3>FAISS Retrieval</h3>
          <p>MiniLM embeddings and FAISS vector search retrieve the most relevant chunks for each question.</p>
        </div>
        <div className="info-card">
          <Sparkles size={24} />
          <h3>Agentic Answering</h3>
          <p>LangChain coordinates query processing, retrieval, context selection and LLM answer generation.</p>
        </div>
        <div className="info-card">
          <History size={24} />
          <h3>Saved Chats</h3>
          <p>Questions, answers, sources and page references are stored for later review.</p>
        </div>
      </section>

      <section id="learn" className="auth-info-section learn-section">
        <span className="section-kicker">Learn</span>
        <h2>How the system works</h2>
        <div className="learn-steps">
          <span>1. Upload documents</span>
          <span>2. Create chunks and embeddings</span>
          <span>3. Search FAISS index</span>
          <span>4. Generate cited answer</span>
        </div>
      </section>

      <footer className="auth-footer">(c) 2026 RAG AI. All rights reserved. | LangChain | FAISS | Documentation | Privacy Policy</footer>
    </main>
  );
}

function Sidebar({ page, setPage, user, onLogout }) {
  const items = [["dashboard", BarChart3, "Dashboard"], ["documents", FileText, "Upload Documents"], ["qa", MessageSquareText, "Ask Questions"], ["history", History, "Query History"], ["profile", User, "Profile"]];
  return (
    <aside className="sidebar">
      <div className="side-brand"><div>AI</div><h2>RAG AI</h2><p>Intelligent Document Assistant</p></div>
      <nav>
        {items.map(([key, Icon, label]) => <button key={key} className={page === key ? "active" : ""} onClick={() => setPage(key)}><Icon size={18} />{label}</button>)}
        <button onClick={onLogout}><LogOut size={18} />Logout</button>
      </nav>
      <div className="status"><b>System Status</b><p>Vector DB Connected</p><p>LLM Service Ready</p><p>MiniLM Ready</p></div>
      <small>{user.email}</small>
    </aside>
  );
}

function Dashboard({ stats, docs, setPage }) {
  const cards = [["Total Documents", stats.documents, FileText], ["Total Questions", stats.questions, MessageSquareText], ["Successful Answers", stats.successful_answers, CheckCircle2], ["Avg. Confidence", `${stats.avg_confidence || 0}%`, BarChart3]];
  return (
    <section className="page">
      <div className="metrics">{cards.map(([name, value, Icon]) => <div className="card" key={name}><Icon /><p>{name}</p><h2>{value}</h2></div>)}</div>
      <div className="two-col">
        <div className="panel"><div className="panel-head"><h2>Your Documents</h2><button onClick={() => setPage("documents")}><UploadCloud size={16} />Upload New</button></div><DocumentList docs={docs} /></div>
        <div className="panel hero"><Sparkles /><h2>Document-grounded Q&A</h2><p>Upload PDFs or TXT files and ask questions with page-level citations.</p><button onClick={() => setPage("qa")}>Start Asking</button></div>
      </div>
    </section>
  );
}

function DocumentList({ docs }) {
  if (!docs.length) return <div className="empty">No documents uploaded yet.</div>;
  return <div className="docs">{docs.map((d) => <div className="doc" key={d.id}><span>{d.file_type || "PDF"}</span><div><b>{d.filename}</b><p>{d.pages} pages | {d.chunks} chunks</p></div><em>Processed</em></div>)}</div>;
}

function UploadPage({ user, refresh }) {
  const [files, setFiles] = useState([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function upload(event) {
    event.preventDefault();
    if (!files.length) return setMessage("Select PDF or TXT files first.");
    setBusy(true);
    setMessage("");
    try {
      const body = new FormData();
      body.append("user_id", user.id);
      [...files].forEach((file) => body.append("files", file));
      await fetchJson("/upload", { method: "POST", body });
      setMessage("Documents uploaded and indexed successfully.");
      await refresh();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }
  return <section className="page"><div className="panel"><h2>Upload Documents</h2><form onSubmit={upload}><label className="drop"><UploadCloud size={46} /><b>Choose PDF or TXT files</b><input type="file" multiple accept=".pdf,.txt" onChange={(e) => setFiles(e.target.files)} /></label><button className="primary" disabled={busy}>{busy ? "Processing..." : "Index Documents"}</button></form>{message && <p className={message.includes("success") ? "success" : "error"}>{message}</p>}</div></section>;
}

function QaPage({ user, docs, refresh }) {
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("Normal Search");
  const [selected, setSelected] = useState("All Documents");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  async function ask(event) {
    event.preventDefault();
    if (!question.trim()) return;
    const q = question.trim();
    setMessages((old) => [...old, { role: "user", content: q }]);
    setQuestion("");
    setLoading(true);
    try {
      const data = await fetchJson("/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q, mode, selected_document: selected, user_id: user.id, session_id: user.session_id }) });
      setMessages((old) => [...old, { role: "assistant", ...data }]);
      await refresh();
    } catch (error) {
      setMessages((old) => [...old, { role: "assistant", answer: error.message, sources: [] }]);
    } finally {
      setLoading(false);
    }
  }
  return (
    <section className="qa">
      <div className="qa-head"><h2>Ask a Question</h2><select value={selected} onChange={(e) => setSelected(e.target.value)}><option>All Documents</option>{docs.map((d) => <option key={d.id}>{d.filename}</option>)}</select><button onClick={() => setMessages([])}>Clear Chat</button></div>
      <div className="chat">{!messages.length && <div className="empty">Ask your document question here.</div>}{messages.map((m, i) => <div className={`msg ${m.role}`} key={i}><div className="avatar">{m.role === "user" ? <User size={18} /> : <Bot size={18} />}</div><div className="bubble"><b>{m.role === "user" ? "You" : "AI Assistant"}</b><p>{m.role === "user" ? m.content : m.answer}</p>{m.steps?.length > 0 && <div className="steps">{m.steps.map((s) => <span key={s}>{s}</span>)}</div>}{m.sources?.length > 0 && <details open><summary>Sources from your document</summary>{m.sources.map((s, n) => <div className="source" key={n}><b>{s.document_name} | Page {s.page_number}</b><p>{s.content}</p>{s.preview_url && <details className="page-preview"><summary>Page Preview</summary><img src={apiUrl(s.preview_url)} alt={`${s.document_name} page ${s.page_number}`} loading="lazy" /></details>}</div>)}</details>}{m.role === "assistant" && <button onClick={() => navigator.clipboard.writeText(m.answer || "")}><Copy size={14} />Copy</button>}</div></div>)}{loading && <p className="typing">AI is generating answer...</p>}</div>
      <form className="askbar" onSubmit={ask}><input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Type your question here..." /><button type="button" className={mode === "Normal Search" ? "active" : ""} onClick={() => setMode("Normal Search")}><Search size={16} />Search</button><button type="button" className={mode === "Agentic Deep Search" ? "active" : ""} onClick={() => setMode("Agentic Deep Search")}><Sparkles size={16} />Deep Search</button><button className="send"><Send size={16} />Send</button></form>
    </section>
  );
}

function HistoryPage({ history }) {
  return <section className="page"><div className="panel"><h2>Query History</h2>{!history.length && <div className="empty">No saved chats yet.</div>}{history.map((h) => <div className="history" key={h.id}><b>{h.query}</b><p>{h.answer}</p><span>{h.search_mode} | {Math.round((h.confidence || 0) * 100)}%</span></div>)}</div></section>;
}

function ProfilePage({ user, stats }) {
  return <section className="page"><div className="panel profile"><User size={48} /><h2>{user.full_name}</h2><p>{user.email}</p><div><span><FileText />{stats.documents} documents</span><span><Database />PostgreSQL + FAISS</span><span><Shield />Secure login</span></div></div></section>;
}

export default function App() {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem("ragUser") || "null"));
  const [page, setPage] = useState("qa");
  const [stats, setStats] = useState({ documents: 0, questions: 0, successful_answers: 0, avg_confidence: 0 });
  const [docs, setDocs] = useState([]);
  const [history, setHistory] = useState([]);

  async function refresh(current = user) {
    if (!current?.id) return;
    const [s, d, h] = await Promise.all([fetchJson(`/stats/${current.id}`), fetchJson(`/documents/${current.id}`), fetchJson(`/history/${current.id}`)]);
    setStats(s);
    setDocs(d.documents || []);
    setHistory(h.history || []);
  }

  useEffect(() => { refresh(); }, [user]);

  if (!user) return <AuthPage onLogin={(u) => { setUser(u); refresh(u); }} />;

  return <ChatWorkspace user={user} docs={docs} refresh={refresh} fetchJson={fetchJson} apiUrl={apiUrl} page={page} setPage={setPage} onLogout={() => { localStorage.removeItem("ragUser"); setUser(null); setPage("qa"); }}>
    {page === "dashboard" && <Dashboard stats={stats} docs={docs} setPage={setPage} />}
    {page === "documents" && <UploadPage user={user} refresh={refresh} />}
    {page === "history" && <HistoryPage history={history} />}
    {page === "profile" && <ProfilePage user={user} stats={stats} />}
  </ChatWorkspace>;
}
