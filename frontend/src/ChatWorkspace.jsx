import { useEffect, useRef, useState } from "react";
import { ArrowUp, AudioLines, BarChart3, Check, ChevronDown, Copy, FileText, GitCompare, LogOut, Menu, MessageSquare, MoreHorizontal, PanelLeftClose, PanelLeftOpen, Paperclip, Pencil, Plus, RotateCcw, Search, Sparkles, ThumbsDown, ThumbsUp, User, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import DiagramView from "./DiagramView";
import VoiceRecorder from "./VoiceRecorder";
import MessageEditor from "./MessageEditor";
import "./chat.css";

const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const suggestions = [
  [FileText, "Summarize a document", "Summarize the uploaded document."],
  [Sparkles, "Explain a complex topic", "Explain the main concepts in the uploaded document in simple terms."],
  [MessageSquare, "Ask about your files", "What are the key findings in the uploaded document?"],
  [GitCompare, "Compare two documents", "Compare the uploaded documents and highlight their differences."]
];

function groupName(value) {
  const date = new Date(value);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const days = Math.floor((today - new Date(date.getFullYear(), date.getMonth(), date.getDate())) / 86400000);
  return days <= 0 ? "Today" : days === 1 ? "Yesterday" : days <= 7 ? "Previous 7 Days" : days <= 30 ? "Previous 30 Days" : "Older";
}

function timeLabel(value) {
  const date = new Date(value || Date.now());
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

export default function ChatWorkspace({ user, docs, refresh, fetchJson, apiUrl, page, setPage, onLogout, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [chats, setChats] = useState([]);
  const [active, setActive] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [search, setSearch] = useState(null);
  const [menu, setMenu] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [files, setFiles] = useState([]);
  const [selected, setSelected] = useState("All Documents");
  const [mode, setMode] = useState("Normal Search");
  const [format, setFormat] = useState("Text");
  const [editingId, setEditingId] = useState(null);
  const [profile, setProfile] = useState(false);
  const [archived, setArchived] = useState(false);
  const [copied, setCopied] = useState(null);
  const [ratings, setRatings] = useState({});
  const end = useRef(null);
  const input = useRef(null);
  const fileInput = useRef(null);
  const loadVersion = useRef(0);

  async function loadChats() {
    const data = await fetchJson(`/chats/user/${user.id}`);
    setChats(data.chats || []);
  }
  useEffect(() => { loadChats().catch(e => setError(e.message)); }, [user.id, docs.length]);
  useEffect(() => { if (page !== "qa") loadChats().catch(e => setError(e.message)); }, [page]);
  useEffect(() => {
    if (messages.length || busy) end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);
  useEffect(() => {
    if (input.current) {
      input.current.style.height = "auto";
      input.current.style.height = Math.min(input.current.scrollHeight, 180) + "px";
    }
  }, [draft, page]);

  function newChat() {
    if (busy) return;
    loadVersion.current++;
    setActive(null); setMessages([]); setDraft(""); setFiles([]); setError("");
    setPage("qa"); setDrawer(false); setMenu(null);
    setTimeout(() => input.current?.focus(), 0);
  }
  async function openChat(id) {
    if (busy) return;
    const version = ++loadVersion.current;
    setError(""); setMenu(null);
    try {
      const data = await fetchJson(`/chats/${id}`);
      if (version !== loadVersion.current) return;
      setActive(id); setMessages((data.messages || []).flatMap(m => [
        { role: "user", content: m.query, timestamp: m.timestamp, query_id: m.id },
        { role: "assistant", ...m, query_id: m.id }
      ]));
      setSelected(data.chat.document_name || "All Documents");
      setPage("qa"); setDrawer(false); setFiles([]); setDraft("");
    } catch (e) { setError(e.message); }
  }
  async function rename(id) {
    const title = window.prompt("Rename conversation", chats.find(c => c.id === id)?.title);
    if (!title?.trim()) return;
    try { await fetchJson(`/chats/${id}`, json("PATCH", { title: title.trim() })); await loadChats(); }
    catch (e) { setError(e.message); }
    setMenu(null);
  }
  async function remove(id) {
    if (!window.confirm("Delete this conversation and its messages?")) return;
    try {
      await fetchJson(`/chats/${id}`, { method: "DELETE" });
      if (active === id) newChat();
      await loadChats();
    } catch (e) { setError(e.message); }
    setMenu(null);
  }
  async function chatAction(id, action) {
    setMenu(null);
    setError("");
    try {
      if (action === "pin" || action === "archive") {
        const chat = chats.find(c => c.id === id);
        await fetchJson(`/chats/${id}/${action}`, action === "pin" ? { method: "POST" } : json("POST", { archived: !chat.is_archived }));
        if (action === "archive" && active === id) newChat();
        await loadChats();
      } else if (action === "duplicate") {
        const copy = await fetchJson(`/chats/${id}/duplicate`, { method: "POST" });
        await loadChats();
        setArchived(false);
        await openChat(copy.id);
      } else {
        const data = await fetchJson(`/chats/${id}`);
        const content = [data.chat.title, ...data.messages.map(m => `You: ${m.query}\nRAG AI: ${m.answer}`)].join("\n\n");
        if (action === "share") {
          await navigator.clipboard.writeText(content);
          setCopied("chat");
          setTimeout(() => setCopied(null), 2500);
        } else if (action === "pdf") {
          const win = window.open("", "_blank");
          if (!win) throw new Error("Allow pop-ups to print or save this chat as PDF.");
          win.document.title = data.chat.title;
          const pre = win.document.createElement("pre");
          pre.style.whiteSpace = "pre-wrap";
          pre.style.fontFamily = "system-ui, sans-serif";
          pre.textContent = content;
          win.document.body.appendChild(pre);
          win.print();
        }
      }
    } catch (e) { setError(e.message); }
  }
  async function send(event, voiceText = "") {
    event?.preventDefault();
    const question = [draft.trim(), voiceText.trim()].filter(Boolean).join(" ") || (files.length ? "Summarize the uploaded document." : "");
    if (!question || busy) return;
    loadVersion.current++;
    setBusy(true); setError("");
    let chatId = active;
    let documentSelection = selected;
    try {
      if (files.length) {
        const body = new FormData();
        body.append("user_id", user.id);
        files.forEach(file => body.append("files", file));
        const upload = await fetchJson("/upload", { method: "POST", body });
        const first = upload.documents?.[0];
        if (first?.chat_id) {
          chatId = first.chat_id;
          documentSelection = first.filename;
          setActive(chatId); setSelected(documentSelection); setMessages([]);
        }
        setFiles([]);
        await loadChats();
        await refresh();
      }
      if (!chatId) {
        const chat = await fetchJson("/chats", json("POST", { user_id: user.id, title: question.slice(0, 55) }));
        chatId = chat.id; setActive(chatId);
      }
      const timestamp = new Date().toISOString();
      setMessages(old => [...old, { role: "user", content: question, timestamp }]);
      setDraft("");
        const data = await fetchJson("/ask", json("POST", { question, mode, explanation_format: format, selected_document: documentSelection, user_id: user.id, session_id: user.session_id, chat_session_id: chatId }));
      setMessages(old => [...old.map((m, i) => i === old.length - 1 && m.role === "user" ? { ...m, query_id: data.query_id } : m), { role: "assistant", ...data, question, timestamp: new Date().toISOString(), mode, selected: documentSelection }]);
      await loadChats();
    } catch (e) {
      setError(e.message);
      if (chatId) {
        try {
          const saved = await fetchJson(`/chats/${chatId}`);
          setMessages((saved.messages || []).flatMap(m => [
            { role: "user", content: m.query, timestamp: m.timestamp, query_id: m.id },
            { role: "assistant", ...m, query_id: m.id }
          ]));
          if (!saved.messages?.length) setDraft(question);
        } catch { setDraft(question); }
      }
      loadChats().catch(() => {});
    } finally { setBusy(false); }
  }
  async function regenerate(message, index) {
    if (busy || !message.query_id) return;
    const question = message.query || message.question || messages[index - 1]?.content;
    if (!question) return;
    setBusy(true); setError("");
    try {
      const data = await fetchJson(`/queries/${message.query_id}/regenerate`, json("POST", {
        question, mode: message.mode || message.search_mode || mode, selected_document: message.selected || selected
      }));
      setMessages(old => old.map((m, i) => i === index ? { ...m, diagram: null, ...data } : m));
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function saveEdit(id, question) {
    if (!id || busy) return;
    const answer = messages.find(m => m.role === "assistant" && m.query_id === id);
    setBusy(true); setError("");
    try {
      const data = await fetchJson(`/queries/${id}/edit`, json("POST", {
        question, mode: answer?.mode || answer?.search_mode || mode,
        selected_document: answer?.selected || selected
      }));
      setMessages(old => old.map(m => {
        if (m.query_id !== id) return m;
        return m.role === "user" ? { ...m, content: question } : { ...m, diagram: null, ...data, question };
      }));
      setEditingId(null);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function feedback(id, rating) {
    if (!id) return;
    try {
      await fetchJson("/feedback", json("POST", { query_id: id, rating }));
      setRatings(old => ({ ...old, [id]: rating }));
    } catch (e) { setError(e.message); }
  }
  async function copy(message, index) {
    try {
      await navigator.clipboard.writeText(message.answer || "");
      setCopied(index); setTimeout(() => setCopied(null), 1800);
    } catch { setError("Clipboard is unavailable in this browser."); }
  }
  function navigate(next) { if (!busy) { setPage(next); setDrawer(false); setProfile(false); } }
  const visibleChats = chats.filter(c => Boolean(c.is_archived) === archived && (!search || c.title.toLowerCase().includes(search.toLowerCase())));
  return <div className={`cw ${collapsed ? "cw-collapsed" : ""}`}>
    {drawer && <button className="cw-backdrop" aria-label="Close sidebar" onClick={() => setDrawer(false)} />}
    <aside className={`cw-side ${drawer ? "cw-drawer" : ""}`}>
      <div className="cw-brand"><span className="cw-mark"><AudioLines size={20} /></span><strong>RAG AI</strong>
        <button className="cw-icon cw-collapse" aria-label="Toggle sidebar" onClick={() => { setCollapsed(!collapsed); setDrawer(false); }}><PanelLeftClose size={19} /></button>
      </div>
      <div className="cw-side-actions">
        <button onClick={newChat} title="New chat"><Plus size={19} /><span>New chat</span></button>
        <button title="Search chats" onClick={() => { setSearch(search === null ? "" : null); setCollapsed(false); }}><Search size={19} /><span>Search chats</span></button>
      </div>
      <div className="cw-history">
        {search !== null && <div className="cw-search"><input autoFocus placeholder="Search chats" value={search} onChange={e => setSearch(e.target.value)} /><button className="cw-icon" onClick={() => setSearch(null)} aria-label="Close search"><X size={16} /></button></div>}
        <button className="cw-archive-toggle" onClick={() => { setArchived(!archived); setMenu(null); }}>{archived ? "Back to chats" : "Archived chats"}</button>
        {["Pinned", "Today", "Yesterday", "Previous 7 Days", "Previous 30 Days", "Older"].map(group => {
          const items = visibleChats.filter(c => (c.is_pinned ? "Pinned" : groupName(c.updated_at)) === group);
          return items.length > 0 && <section key={group}><h3>{group}</h3>{items.map(c => <div className={`cw-chat-row ${active === c.id && page === "qa" ? "selected" : ""}`} key={c.id}>
            <button className="cw-chat-name" onClick={() => openChat(c.id)} title={c.title}>{c.title}</button>
            <button className="cw-icon" aria-label={`Options for ${c.title}`} onClick={() => setMenu(menu === c.id ? null : c.id)}><MoreHorizontal size={17} /></button>
            {menu === c.id && <div className="cw-menu"><button onClick={() => chatAction(c.id, "pin")}>{c.is_pinned ? "Unpin" : "Pin chat"}</button><button onClick={() => chatAction(c.id, "share")}>Copy for sharing</button><button onClick={() => chatAction(c.id, "pdf")}>Save as PDF</button><button onClick={() => chatAction(c.id, "duplicate")}>Duplicate</button><button onClick={() => chatAction(c.id, "archive")}>{c.is_archived ? "Unarchive" : "Archive"}</button><button onClick={() => rename(c.id)}>Rename</button><button onClick={() => remove(c.id)}>Delete</button></div>}
          </div>)}</section>;
        })}
        {search && !visibleChats.length && <p className="cw-muted">No matching chats.</p>}
      </div>
      <div className="cw-profile">
        <button onClick={() => setProfile(!profile)}><span className="cw-user-icon">{user.full_name?.[0] || "U"}</span><span className="cw-profile-name">{user.full_name}<small>{user.email}</small></span><ChevronDown size={16} /></button>
        {profile && <div className="cw-menu"><button onClick={() => navigate("profile")}><User size={16} /> Profile</button><button onClick={() => navigate("history")}><MessageSquare size={16} /> Query history</button><button onClick={onLogout}><LogOut size={16} /> Log out</button></div>}
      </div>
    </aside>
    <main className="cw-main">
      <header className="cw-top">
        <button className="cw-icon cw-mobile" onClick={() => setDrawer(true)} aria-label="Open sidebar"><Menu size={21} /></button>
        {collapsed && <button className="cw-icon cw-expand" onClick={() => setCollapsed(false)} aria-label="Expand sidebar"><PanelLeftOpen size={20} /></button>}
        <strong>RAG AI</strong><span className="cw-top-spacer" />
        <button onClick={() => navigate("documents")}><FileText size={16} /><span>Documents</span></button>
        <button onClick={() => navigate("dashboard")} aria-label="Dashboard"><BarChart3 size={17} /></button>
        {page !== "qa" && <button onClick={newChat}>Back to chat</button>}
      </header>
      {error && <div className="cw-error" role="alert">{error}<button className="cw-icon" onClick={() => setError("")} aria-label="Dismiss"><X size={16} /></button></div>}
      {copied === "chat" && <div className="cw-error" role="status">Conversation copied.</div>}
      {page !== "qa" ? <div className="cw-extra">{children}</div> : <>
        <div className="cw-scroll">
          {!messages.length ? <div className="cw-welcome">
            <span className="cw-welcome-mark"><Sparkles size={25} /></span>
            <h1>How can I help you today?</h1>
            <p>Your document assistant for finding answers, exploring ideas, and comparing files.</p>
            <div className="cw-suggestions">{suggestions.map(([Icon, label, prompt]) => <button key={label} onClick={() => { setDraft(prompt); input.current?.focus(); }}><Icon size={19} /><span>{label}</span></button>)}</div>
          </div> : <div className="cw-thread">{messages.map((m, index) => <article className={`cw-message ${m.role}`} key={index}>
            {m.role === "user" ? <div className="cw-user-content">
              {editingId === m.query_id && m.query_id ? <MessageEditor key={m.query_id} initialText={m.content} busy={busy} onSave={text => saveEdit(m.query_id, text)} onCancel={() => setEditingId(null)} /> :
                <><div className="cw-user-bubble">{m.content}<time>{timeLabel(m.timestamp)}</time></div>
                {m.query_id && <button className="cw-icon cw-edit-button" onClick={() => setEditingId(m.query_id)} disabled={busy} title="Edit message" aria-label="Edit message"><Pencil size={15} /></button>}</>}
            </div> :
              <><span className="cw-answer-mark"><Sparkles size={17} /></span><div className="cw-answer">
                {!(m.explanation_format === "Diagram" && m.diagram) && <div className="cw-markdown"><ReactMarkdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex]}>{m.answer || ""}</ReactMarkdown></div>}
                {m.diagram && <DiagramView diagram={m.diagram} />}
                {m.diagram_error && <p role="alert">{m.diagram_error}</p>}
                {!!m.steps?.length && <details className="cw-sources"><summary>Agent workflow</summary><ol>{m.steps.map((step, i) => <li key={i}>{step}</li>)}</ol></details>}
                {!!m.sources?.length && <details className="cw-sources"><summary>Sources ({m.sources.length})</summary>{m.sources.map((s, i) => <div key={i}><b>{s.document_name} · Page {s.page_number}</b><p>{s.content}</p>{s.preview_url && <details><summary>Page preview</summary><img src={apiUrl(s.preview_url)} alt="Document page preview" loading="lazy" /></details>}</div>)}</details>}
                <div className="cw-tools">
                  <button className="cw-icon" onClick={() => copy(m, index)} title={copied === index ? "Copied!" : "Copy response"} aria-label={copied === index ? "Copied!" : "Copy response"}>{copied === index ? <Check size={16} /> : <Copy size={16} />}</button>
                  {copied === index && <span className="cw-copy-status" role="status">Copied!</span>}
                  <button className="cw-icon" disabled={busy} onClick={() => regenerate(m, index)} title="Regenerate response"><RotateCcw size={16} /></button>
                  <button className="cw-icon" disabled={!m.query_id} onClick={() => feedback(m.query_id, "helpful")} title="Helpful" aria-pressed={ratings[m.query_id] === "helpful"}><ThumbsUp size={16} /></button>
                  <button className="cw-icon" disabled={!m.query_id} onClick={() => feedback(m.query_id, "not_helpful")} title="Not helpful" aria-pressed={ratings[m.query_id] === "not_helpful"}><ThumbsDown size={16} /></button>
                  <time>{timeLabel(m.timestamp)}</time>
                </div>
              </div></>}
          </article>)}</div>}
          {busy && <div className="cw-loading" role="status"><span /><span /><span /> Generating answer</div>}
          <div ref={end} />
        </div>
        <div className="cw-compose-wrap">
          <form className="cw-compose" onSubmit={send}>
            {!!files.length && <div className="cw-file-list">{files.map((f, i) => <button type="button" key={i} onClick={() => setFiles(old => old.filter((_, n) => n !== i))}>{f.name} <X size={13} /></button>)}</div>}
            <textarea ref={input} rows={1} value={draft} onChange={e => setDraft(e.target.value)} placeholder="Ask a question about your documents..." onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
            <div className="cw-compose-tools">
              <input ref={fileInput} type="file" multiple accept=".pdf,.txt" hidden onChange={e => { const picked = Array.from(e.target.files || []); setFiles(old => [...old, ...picked]); e.target.value = ""; }} />
              <button type="button" className="cw-icon" onClick={() => fileInput.current?.click()} title="Attach PDF or TXT"><Paperclip size={19} /></button>
              <select aria-label="Document selection" value={selected} onChange={e => setSelected(e.target.value)}><option>All Documents</option>{docs.map(d => <option key={d.id}>{d.filename}</option>)}</select>
              <select aria-label="Search mode" value={mode} onChange={e => setMode(e.target.value)}><option>Normal Search</option><option>Agentic Deep Search</option></select>
              <select aria-label="Explanation format" value={format} onChange={e => setFormat(e.target.value)}><option>Text</option><option>Diagram</option><option>Text + Diagram</option></select>
              <span className="cw-top-spacer" />
              <VoiceRecorder disabled={busy} onError={setError} onSend={text => send(null, text)}
                onDraft={text => setDraft(old => [old.trim(), text].filter(Boolean).join(" "))} />
              <button className="cw-send" disabled={busy || (!draft.trim() && !files.length)} aria-label="Send message"><ArrowUp size={19} /></button>
            </div>
          </form>
          <p className="cw-disclaimer">Check important information against the source documents.</p>
        </div>
      </>}
    </main>
  </div>;
}
