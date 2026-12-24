import { useEffect, useRef } from "react";

export default function VoiceWaveform({ analyser }) {
  const canvas = useRef(null);
  useEffect(() => {
    if (!analyser || !canvas.current) return;
    const element = canvas.current;
    const ctx = element.getContext("2d");
    if (!ctx) return;
    const spectrum = new Uint8Array(analyser.frequencyBinCount);
    const bars = new Float32Array(120);
    let frame = 0;
    let width = 0;
    let height = 0;
    function resize() {
      const rect = element.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      const ratio = window.devicePixelRatio || 1;
      element.width = Math.round(width * ratio);
      element.height = Math.round(height * ratio);
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    }
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    resize();
    function draw() {
      analyser.getByteFrequencyData(spectrum);
      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = "#858b87";
      const step = width / bars.length;
      for (let i = 0; i < bars.length; i++) {
        // Logarithmic frequency bands keep speech frequencies visible.
        const lo = Math.floor(Math.pow(spectrum.length, i / bars.length)) - 1;
        const hi = Math.max(lo + 1, Math.floor(Math.pow(spectrum.length, (i + 1) / bars.length)));
        let peak = 0;
        for (let bin = lo; bin < Math.min(hi, spectrum.length); bin++) peak = Math.max(peak, spectrum[bin]);
        const target = peak / 255;
        bars[i] += (target - bars[i]) * (target > bars[i] ? .4 : .16);
        const barHeight = Math.min(height - 2, 2.5 + bars[i] * (height - 4));
        const barWidth = Math.min(3, Math.max(1, step * .42));
        ctx.beginPath();
        ctx.roundRect(i * step + (step - barWidth) / 2, (height - barHeight) / 2, barWidth, barHeight, barWidth / 2);
        ctx.fill();
      }
      frame = requestAnimationFrame(draw);
    }
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [analyser]);
  return <canvas ref={canvas} className="cw-voice-wave" aria-label="Live microphone audio levels" role="img" />;
}
