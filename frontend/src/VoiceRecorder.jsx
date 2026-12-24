import { useEffect, useRef, useState } from "react";
import { ArrowUp, Mic, Square, X } from "lucide-react";
import VoiceWaveform from "./VoiceWaveform";

export default function VoiceRecorder({ onSend, onDraft, onError, disabled }) {
  const [analyser, setAnalyser] = useState(null);
  const [active, setActive] = useState(false);
  const [pending, setPending] = useState(false);
  const [transcript, setTranscript] = useState("");
  const resources = useRef({});
  const generation = useRef(0);
  const words = useRef("");
  const sendRequested = useRef(false);
  const callbacks = useRef({ onSend, onDraft, onError });
  callbacks.current = { onSend, onDraft, onError };

  function release() {
    const r = resources.current;
    r.source?.disconnect();
    r.stream?.getTracks().forEach(track => { track.onended = null; track.stop(); });
    if (r.context && r.context.state !== "closed") r.context.close().catch(() => {});
    r.source = null; r.stream = null; r.context = null;
    setAnalyser(null);
  }
  function cancel() {
    generation.current++;
    const r = resources.current;
    if (r.recognition) {
      r.recognition.onend = null;
      r.recognition.onerror = null;
      r.recognition.abort();
    }
    release();
    resources.current = {};
    words.current = ""; sendRequested.current = false;
    setTranscript(""); setActive(false); setPending(false);
  }
  useEffect(() => () => {
    generation.current++;
    const r = resources.current;
    if (r.recognition) {
      r.recognition.onend = null;
      r.recognition.onerror = null;
      r.recognition.abort();
    }
    r.source?.disconnect();
    r.stream?.getTracks().forEach(t => t.stop());
    if (r.context && r.context.state !== "closed") r.context.close().catch(() => {});
  }, []);

  function finishSend() {
    const text = words.current.trim();
    if (!text) return;
    cancel();
    callbacks.current.onSend?.(text);
  }
  function stop() {
    generation.current++;
    const recognition = resources.current.recognition;
    release();
    setPending(false);
    if (recognition) {
      setActive(false);
      try { recognition.stop(); }
      catch { finishStop(); }
    } else {
      finishStop();
    }
  }
  function finishStop() {
    if (sendRequested.current) {
      finishSend();
      return;
    }
    const text = words.current.trim();
    cancel();
    if (text) callbacks.current.onDraft?.(text);
  }
  async function start() {
    if (disabled || pending) return;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!navigator.mediaDevices?.getUserMedia || !Audio) {
      onError("Microphone capture requires a supported browser on localhost or HTTPS.");
      return;
    }
    const version = ++generation.current;
    setPending(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (version !== generation.current) { stream.getTracks().forEach(t => t.stop()); return; }
      const r = resources.current;
      r.stream = stream;
      const context = new Audio();
      r.context = context;
      const node = context.createAnalyser();
      node.fftSize = 1024;
      node.smoothingTimeConstant = .75;
      r.source = context.createMediaStreamSource(stream);
      r.source.connect(node);
      await context.resume();
      if (version !== generation.current) return;
      stream.getAudioTracks().forEach(track => { track.onended = stop; });
      setActive(true); setAnalyser(node);
      const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (Speech) {
        const recognition = new Speech();
        r.recognition = recognition;
        recognition.lang = "en-US";
        recognition.continuous = true;
        recognition.interimResults = true;
        const prefix = words.current.trim();
        recognition.onresult = event => {
          const parts = Array.from(event.results).map(result => result[0].transcript);
          words.current = [prefix, ...parts].filter(Boolean).join(" ").trim();
          setTranscript(words.current);
        };
        recognition.onerror = () => {
          sendRequested.current = false;
          callbacks.current.onError("Browser dictation could not complete. You can cancel and type your message.");
        };
        recognition.onend = () => {
          r.recognition = null;
          release();
          finishStop();
        };
        try { recognition.start(); }
        catch { r.recognition = null; onError("Browser dictation could not start."); }
      }
    } catch (e) {
      if (version !== generation.current) return;
      cancel();
      onError(e.name === "NotAllowedError" ? "Microphone permission was denied. Allow microphone access in your browser." : "Could not start the microphone. Check your audio device.");
    } finally {
      if (version === generation.current) setPending(false);
    }
  }
  function submit() {
    sendRequested.current = true;
    if (resources.current.recognition) {
      stop();
    } else if (words.current.trim()) {
      finishSend();
    } else {
      sendRequested.current = false;
      onError("No speech text is available. Browser speech recognition is required to send voice input.");
    }
  }
  return <>
    {active && <div className="cw-voice-bar" role="group" aria-label="Voice input">
      <button type="button" className="cw-voice-control" onClick={cancel} title="Cancel voice input" aria-label="Cancel voice input"><X size={21} /></button>
      {analyser && <span className="cw-voice-listening" role="status">Listening...</span>}
      <div className="cw-voice-center">
        {analyser ? <VoiceWaveform analyser={analyser} /> : <span className="cw-voice-paused">{transcript || "Recording stopped"}</span>}
      </div>
      <button type="button" className="cw-voice-control" onClick={analyser ? stop : start} disabled={pending}
        title={analyser ? "Stop recording" : "Resume recording"} aria-label={analyser ? "Stop recording" : "Resume recording"}>
        {analyser ? <Square size={16} fill="currentColor" /> : <Mic size={18} />}
      </button>
      <button type="button" className="cw-voice-send" onClick={submit} title="Send transcribed message" aria-label="Send voice message"><ArrowUp size={21} /></button>
    </div>}
    <button type="button" className="cw-icon" onClick={start} disabled={disabled || pending || active}
      title="Voice input. Browser speech recognition may process audio online." aria-label="Start microphone">
      <Mic size={19} />
    </button>
  </>;
}
