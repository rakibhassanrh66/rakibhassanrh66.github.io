/** Drawn marks: monogram, signature, contour map and one diagram per project. */

export const Monogram = ({ className = '' }: { className?: string }) => (
  <svg className={`monogram ${className}`} viewBox="0 0 64 40" aria-hidden="true">
    <path d="M6 38 13 3h12c7 0 9 4 8 9s-5 9-11 9H11M20 21l9 17" /><path d="m40 38 7-35M58 38l1-5M61 3l-3.200 16.500H44" />
  </svg>
);

export const Signature = ({ className = '' }: { className?: string }) => (
  <svg className={`signature ${className}`} viewBox="0 0 640 260" aria-hidden="true">
    <path pathLength={1} d="M92 226C112 160 134 88 160 34M84 76C120 30 206 8 222 48c14 38-48 72-98 78 40 14 66 62 108 74 26 6 44-18 56-44 10-22 34-30 44-14-20-18-54 4-56 32-2 26 34 22 46-2l12-28c-6 22-10 46 8 46 26 0 58-70 84-150-22 60-36 112-40 148 14-32 40-58 58-52 14 8-16 28-46 30 20 2 30 26 52 22 22-6 30-30 38-50-8 22-14 48 4 50 24 0 48-74 66-138-20 60-34 104-32 132 6 22 46 0 44-28-2-14-22-14-32 2" />
    <path pathLength={1} d="M498 96l3 3M60 246C220 206 430 206 604 232" />
  </svg>
);

// Orthogonal network routes with nodes at the ends and joints.
const ROUTES = [
  'M-20 120H220L300 200H560L640 120H900', 'M1460 90H1180L1100 170V330L1010 420H820', 'M-20 520H140L240 420H420',
  'M420 420L520 520H760L860 620H1460', 'M300 200V340L380 420', 'M640 120V-20', 'M1100 330H1460', 'M760 520V780', 'M140 520V780',
];
const NODES = [[220, 120], [300, 200], [560, 200], [900, 120], [1100, 170], [820, 420], [240, 420], [420, 420], [760, 520], [860, 620], [1100, 330], [140, 520]];
export const Contours = () => (
  <svg className="contours" viewBox="0 0 1440 760" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    {ROUTES.map((d, i) => <g key={d}><path d={d} /><path className="packet" pathLength={100} d={d} style={{ '--i': i } as React.CSSProperties} /></g>)}
    {NODES.map(([x, y]) => <rect key={`${x}-${y}`} x={x - 5} y={y - 5} width="10" height="10" />)}
  </svg>
);

const seq = (n: number) => [...Array(n).keys()];

export function ProjectMark({ id }: { id: string }) {
  let body;
  if (id === 'radar') {
    const nodes = [[100, 100], [40, 52], [160, 44], [172, 132], [52, 158], [112, 30], [28, 108], [128, 172]];
    body = (<>
      {[26, 52, 78].map((r) => <circle key={r} cx="100" cy="100" r={r} />)}
      <g className="spin"><path className="hot" d="M100 100V20" /><path d="M100 100 60 31" /></g>
      {nodes.slice(1).map(([x, y]) => <path key={`${x}${y}`} d={`M100 100 ${x} ${y}`} strokeDasharray="3 5" />)}
      {nodes.map(([x, y], i) => <circle key={i} className={i % 3 ? 'dot' : 'dot hotfill'} cx={x} cy={y} r={i ? 5 : 9} />)}
    </>);
  } else if (id === 'detect') {
    body = (<>
      <path d="M100 40 20 180M100 40l80 140M100 60v18M100 96v24M100 140v34" />
      {[[44, 118, 52, 38, '0.94'], [118, 92, 34, 26, '0.88'], [86, 58, 20, 15, '0.71']].map(([x, y, w, h, t], i) => (
        <g key={t} className="box" style={{ '--i': i } as React.CSSProperties}>
          <rect className="hot" x={x} y={y} width={w} height={h} /><text x={x} y={Number(y) - 5}>car {t}</text>
          <path d={`M${Number(x) + 6} ${Number(y) + Number(h) * 0.72}h${Number(w) - 12}l-4-9h${-(Number(w) - 20)}z`} />
        </g>
      ))}
    </>);
  } else if (id === 'cells') {
    body = seq(100).map((i) => {
      const x = i % 10, y = Math.floor(i / 10), v = (Math.sin(x * 0.9) + Math.cos(y * 0.8 + x * 0.4) + 2) / 4;
      return <rect key={i} className="cell" x={22 + x * 16} y={22 + y * 16} width="13" height="13" style={{ '--v': v, '--i': x + y } as React.CSSProperties} />;
    });
  } else if (id === 'gates') {
    body = (<>
      <path d="M20 160h160M20 60h160M52 60v100M100 60v100M148 60v100" />
      {[36, 76, 124, 164].map((x, i) => <g key={x}><circle cx={x} cy="96" r="7" className={i === 2 ? 'hotfill dot' : ''} /><path d={`M${x - 11} 132c0-24 22-24 22 0z`} className={i === 2 ? 'hot' : ''} /></g>)}
      <path className="plane hot" d="M20 38h108l14-10h8l-6 14h20" />
    </>);
  } else if (id === 'network') {
    body = (<>
      {[40, 100, 160].map((x) => <rect key={x} x={x - 17} y="28" width="34" height="18" className={x === 100 ? 'hot' : ''} />)}
      {[25, 62, 100, 138, 175].flatMap((x) => [40, 100, 160].map((t) => <path key={`${x}${t}`} d={`M${t} 46 ${x} 128`} opacity=".55" />))}
      {[25, 62, 100, 138, 175].map((x, i) => <g key={x}><rect x={x - 13} y="128" width="26" height="40" /><path d={`M${x - 7} 138h14M${x - 7} 146h14`} /><circle cx={x} cy="158" r="3" className={i === 3 ? 'dot hotfill' : 'dot'} /></g>)}
    </>);
  } else if (id === 'campus') {
    // A phone with a student ID whose code keeps changing.
    body = (<>
      <rect x="58" y="14" width="84" height="172" rx="12" /><path d="M88 24h24" />
      <circle cx="100" cy="58" r="14" /><path d="M78 92c0-20 44-20 44 0z" />
      {seq(25).map((i) => <rect key={i} className="qr" x={77 + (i % 5) * 9.4} y={106 + Math.floor(i / 5) * 9.4} width="8" height="8" style={{ '--i': (i * 7) % 11 } as React.CSSProperties} />)}
      <path className="hot" d="M72 168h56" /><path d="M20 60h26M20 100h26M20 140h26M154 60h26M154 100h26M154 140h26" strokeDasharray="3 5" />
    </>);
  } else if (id === 'ocr') {
    body = (<>
      <rect x="18" y="36" width="104" height="70" rx="6" /><circle cx="42" cy="62" r="11" /><path d="M27 92c0-16 30-16 30 0M68 54h42M68 68h34M68 82h42" />
      <path className="scan hot" d="M12 40h116" />
      <path d="M70 116v22h26" /><path d="m90 132 7 6-7 6" />
      {seq(9).map((i) => <rect key={i} className="fill-in" x={104 + (i % 3) * 27} y={116 + Math.floor(i / 3) * 20} width="27" height="20" style={{ '--i': i } as React.CSSProperties} />)}
    </>);
  } else if (id === 'latency') {
    body = (<>
      <path d="M20 170h164M20 30v140" /><path d="M20 135h164M20 100h164M20 65h164" strokeDasharray="2 6" opacity=".6" />
      <path opacity=".6" d="M24 90l10-42 10 78 10-60 10 40 10-56 10 72 10-30" />
      <path className="hot trace" pathLength={1} d="M94 92l12 48 12-6 12 4 12-3 12 3 12-2 16 1" /><path d="M94 40v126" strokeDasharray="4 4" /><text x="100" y="44">tuned</text>
    </>);
  } else if (id === 'drive') {
    body = (<>
      <path d="M58 84a26 26 0 0 1 50-10 20 20 0 0 1 34 14 17 17 0 0 1-4 34H62a19 19 0 0 1-4-38z" />
      {seq(5).map((i) => <rect key={i} className={`chunk ${i === 2 ? 'hotfill' : ''}`} x={42 + i * 26} y="150" width="16" height="16" style={{ '--i': i } as React.CSSProperties} />)}
      <path className="hot" d="M100 138v-34M88 114l12-12 12 12" /><path d="M24 178h152" />
    </>);
  } else if (id === 'markdown') {
    body = (<>
      <path d="M20 40h42l16 16v84H20zM62 40v16h16M30 72h36M30 84h36M30 96h24M30 116h36" />
      <path className="hot trace" pathLength={1} d="M88 92h24m-8-8 8 8-8 8" />
      <rect x="122" y="60" width="62" height="64" rx="6" /><text className="md" x="130" y="82"># Title</text><text x="130" y="97">**bold**</text><text x="130" y="112">- list</text>
    </>);
  } else if (id === 'roles') {
    body = (<>
      {[[100, 34, 'admin'], [44, 104, 'teacher'], [156, 104, 'student']].map(([x, y, t], i) => <g key={t} className="box" style={{ '--i': i } as React.CSSProperties}><circle cx={x} cy={y} r="11" className={i ? '' : 'hot'} /><path className={i ? '' : 'hot'} d={`M${Number(x) - 18} ${Number(y) + 32}c0-22 36-22 36 0z`} /><text textAnchor="middle" x={x} y={Number(y) + 46}>{t}</text></g>)}
      <path d="M84 60 60 90M116 60l24 30" strokeDasharray="3 5" /><rect x="86" y="118" width="28" height="22" rx="3" /><path className="hot" d="M92 118v-7a8 8 0 0 1 16 0v7" /><path d="M66 128h16M118 128h16" />
    </>);
  } else if (id === 'quantum') {
    body = (<>
      <circle cx="100" cy="100" r="74" /><ellipse cx="100" cy="100" rx="74" ry="22" /><ellipse cx="100" cy="100" rx="24" ry="74" />
      <path d="M100 14v172M14 100h172" strokeDasharray="3 5" />
      <g className="precess"><path className="hot" d="m100 100 44-50" /><circle className="hotfill dot" cx="144" cy="50" r="7" /></g>
      <text x="107" y="22">|0⟩</text><text x="107" y="190">|1⟩</text>
    </>);
  }
  return <svg className={`mark mark-${id}`} viewBox="0 0 200 200" aria-hidden="true">{body}</svg>;
}

/** Small moving pictures of the daily work. */
export function WorkIcon({ id }: { id: string }) {
  const art: Record<string, React.ReactNode> = {
    ports: (<>{seq(12).map((i) => <rect key={i} className={i === 6 ? 'w-find' : 'w-blink'} style={{ '--i': i } as React.CSSProperties} x={8 + (i % 4) * 13} y={10 + Math.floor(i / 3.999) * 13} width="8" height="8" />)}<path className="w-scan" d="M4 8v44" /></>),
    rack: (<><rect x="12" y="6" width="40" height="52" rx="3" />{seq(4).map((i) => <g key={i}><path d={`M12 ${19 + i * 13}h40`} /><path d={`M18 ${13 + i * 12.7}h14`} /><circle className="w-blink dot" style={{ '--i': i * 2 } as React.CSSProperties} cx="45" cy={13 + i * 12.7} r="2.2" /></g>)}</>),
    shell: (<><rect x="5" y="11" width="54" height="42" rx="4" /><path d="M5 20h54" /><path d="m13 28 7 6-7 6" /><path className="w-type" d="M25 41h22" /></>),
    ocr: (<><path d="M14 6h26l10 10v42H14zM40 6v10h10M21 26h22M21 34h22M21 42h14" /><path className="w-down" d="M8 12h48" /></>),
    roles: (<><circle cx="20" cy="20" r="7" /><path d="M8 42c0-15 24-15 24 0z" /><circle className="w-find2" cx="44" cy="20" r="7" /><path className="w-find2" d="M32 42c0-15 24-15 24 0z" /><path d="M8 54h20M36 54h20" /></>),
    mail: (<><path d="M6 16h52v34H6z" /><path className="w-flap" d="m6 16 26 20 26-20" /><path className="w-check" pathLength={1} d="m40 50 6 6 12-14" /></>),
  };
  return <svg className="work-icon" viewBox="0 0 64 64" aria-hidden="true">{art[id]}</svg>;
}
