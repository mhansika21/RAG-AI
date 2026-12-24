import { useId, useRef, useState } from "react";

function wrap(label) {
  const lines = [""];
  for (const word of label.split(/\s+/)) {
    const i = lines.length - 1;
    if (lines[i] && (lines[i] + " " + word).length > 24) lines.push(word);
    else lines[i] += (lines[i] ? " " : "") + word;
  }
  return lines.slice(0, 4);
}

export default function DiagramView({ diagram }) {
  const id = useId().replace(/:/g, "");
  const svg = useRef(null);
  const [zoom, setZoom] = useState(1);
  if (!diagram?.nodes?.length) return null;
  const nodes = diagram.nodes;
  const radial = ["mindmap", "concept"].includes(diagram.type) && nodes.length > 2;
  const grid = ["comparison", "architecture"].includes(diagram.type);
  const width = radial ? 800 : grid ? 600 : 440;
  const height = radial ? Math.max(620, nodes.length * 55) : Math.max(140, Math.ceil(nodes.length / (grid ? 2 : 1)) * 108 + 24);
  const positions = Object.fromEntries(nodes.map((node, i) => {
    if (radial) {
      const angle = (i - 1) * 2 * Math.PI / (nodes.length - 1) - Math.PI / 2;
      return [node.id, i === 0 ? [width / 2, height / 2] : [
        width / 2 + Math.cos(angle) * 280, height / 2 + Math.sin(angle) * (height / 2 - 65)
      ]];
    }
    return grid ? [node.id, [155 + (i % 2) * 290, 65 + Math.floor(i / 2) * 108]] : [node.id, [190, 65 + i * 108]];
  }));
  function download() {
    const blob = new Blob([new XMLSerializer().serializeToString(svg.current)], { type: "image/svg+xml" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "rag-ai-diagram.svg"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section className="cw-diagram">
    <div className="cw-diagram-head"><strong>Diagram · {diagram.type}</strong><span />
      <button onClick={() => setZoom(Math.max(.75, zoom - .25))} aria-label="Zoom out">−</button>
      <button onClick={() => setZoom(Math.min(2, zoom + .25))} aria-label="Zoom in">+</button>
      <button onClick={download}>Download SVG</button>
    </div>
    <div className="cw-diagram-scroll">
      <svg ref={svg} xmlns="http://www.w3.org/2000/svg" viewBox={`0 0 ${width} ${height}`} width={width * zoom} height={height * zoom} role="img" aria-label={`${diagram.type} diagram`}>
        <defs><marker id={`arrow-${id}`} markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8 Z" fill="#607268" /></marker></defs>
        <rect width={width} height={height} fill="#fafbf9" />
        {(diagram.edges || []).map((edge, i) => {
          const a = positions[edge.from], b = positions[edge.to];
          if (!a || !b) return null;
          let path;
          if (radial || grid) {
            const dx = b[0] - a[0], dy = b[1] - a[1];
            if (!dx && !dy) return null;
            const scale = Math.min(dx ? 94 / Math.abs(dx) : Infinity, dy ? 37 / Math.abs(dy) : Infinity);
            path = `M ${a[0] + dx * scale} ${a[1] + dy * scale} L ${b[0] - dx * scale} ${b[1] - dy * scale}`;
          } else if (b[1] > a[1]) {
            path = `M ${a[0]} ${a[1] + 37} L ${b[0]} ${b[1] - 37}`;
          } else {
            const x = 320 + (i % 4) * 18;
            path = `M 284 ${a[1]} H ${x} V ${b[1]} H 284`;
          }
          return <g key={i}><path d={path} fill="none" stroke="#607268" strokeWidth="2" markerEnd={`url(#arrow-${id})`} />
            {edge.label && !radial && !grid && <text x="296" y={(a[1] + b[1]) / 2} fontSize="11" fill="#43544a">{edge.label}</text>}</g>;
        })}
        {nodes.map(node => {
          const [x, y] = positions[node.id];
          const lines = wrap(node.label);
          return <g key={node.id}>
            <rect x={x - 94} y={y - 37} width="188" height="74" rx="12" fill="#e8efe8" stroke="#809586" />
            <text x={x} y={y - (lines.length - 1) * 8 + (node.source ? -5 : 4)} textAnchor="middle" fontFamily="system-ui, sans-serif" fontSize="13" fill="#26372c">
              {lines.map((line, i) => <tspan key={i} x={x} dy={i ? 16 : 0}>{line}</tspan>)}
            </text>
            {node.source && <text x={x} y={y + 29} textAnchor="middle" fontSize="10" fill="#53665a">Page {node.source.page_number}</text>}
          </g>;
        })}
      </svg>
    </div>
    <small>Page references correspond to the sources listed below.</small>
  </section>;
}
