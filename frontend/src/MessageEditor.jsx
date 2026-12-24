import { useState } from "react";

export default function MessageEditor({ initialText, onSave, onCancel, busy }) {
  const [text, setText] = useState(initialText);
  return <form className="cw-message-editor" onSubmit={e => { e.preventDefault(); if (text.trim() && !busy) onSave(text.trim()); }}>
    <textarea autoFocus value={text} onChange={e => setText(e.target.value)} rows={Math.min(10, Math.max(3, text.split("\n").length + 1))} aria-label="Edit your message" />
    <small>Saving regenerates this answer. Later messages stay unchanged.</small>
    <div><button type="button" onClick={onCancel} disabled={busy}>Cancel</button>
      <button type="submit" disabled={busy || !text.trim()}>{busy ? "Regenerating..." : "Save & regenerate"}</button></div>
  </form>;
}
