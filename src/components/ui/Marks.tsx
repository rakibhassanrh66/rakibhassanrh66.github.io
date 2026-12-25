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
  } else {
    body = seq(9).map((i) => {
      const x = 24 + (i % 3) * 54, y = 24 + Math.floor(i / 3) * 54;
      return <g key={i} className="box" style={{ '--i': i } as React.CSSProperties}><rect x={x} y={y} width="44" height="44" rx="7" className={i === 4 ? 'hot' : ''} /><path d={`M${x + 11} ${y + 16}h22M${x + 11} ${y + 28}h14`} className={i === 4 ? 'hot' : ''} /></g>;
    });
  }
  return <svg className={`mark mark-${id}`} viewBox="0 0 200 200" aria-hidden="true">{body}</svg>;
}
