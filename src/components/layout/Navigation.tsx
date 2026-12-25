import { useDeferredValue, useEffect, useRef, useState } from 'react';
import { useContent } from '@/data/content';
import { gsap, jumpTo, lockScroll, reducedMotion, useGSAP } from '@/lib/motion';
import { Roll } from '@/components/ui/Btn';
import { Contours, Monogram, ProjectMark } from '@/components/ui/Marks';

export const PAGES = [
  { id: 'hero', label: 'Home' }, { id: 'about', label: 'About' }, { id: 'projects', label: 'Projects' },
  { id: 'skills', label: 'Skills' }, { id: 'certificates', label: 'Certificates' }, { id: 'contact', label: 'Contact' },
];
const TILES = ['portrait', 'network', 'radar', 'mask'];

interface Props { isDark: boolean; onToggleTheme: () => void; active: string; tone: string; onTravel: (id: string) => void }

export default function Navigation({ isDark, onToggleTheme, active, tone, onTravel }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const menu = useRef<gsap.core.Timeline | null>(null);
  const [open, setOpen] = useState(false);
  const [hover, setHover] = useState(-1);
  const search = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState('');
  const slowQuery = useDeferredValue(query); // typing stays smooth while the list catches up
  const { projects, skills, certificates, social, documents, posts, downloads } = useContent();
  const pages = posts.length || downloads.length ? [...PAGES.slice(0, -1), { id: 'updates', label: 'Updates' }, ...PAGES.slice(-1)] : PAGES;
  const index = [
    ...pages.map((p) => ({ kind: 'Section', label: p.label, to: p.id })),
    ...projects.map((p) => ({ kind: 'Project', label: p.title, to: 'projects' })),
    ...skills.flatMap((s) => s.items.map((i) => ({ kind: 'Skill', label: i.name, to: 'skills' }))),
    ...downloads.map((d) => ({ kind: 'Download', label: d.title, to: 'updates' })),
    ...posts.map((p) => ({ kind: 'Post', label: p.title, to: 'updates' })),
    ...certificates.map((c) => ({ kind: 'Certificate', label: c.title, to: 'certificates' })),
  ];

  const { contextSafe } = useGSAP(() => {
    const full = 'ellipse(130% 110% at 50% 20%)';
    menu.current = gsap.timeline({ paused: true, defaults: { ease: 'power3.out' } })
      .set('.menu', { visibility: 'visible' })
      .fromTo('.menu', { clipPath: 'ellipse(130% 0% at 50% 0%)' }, { clipPath: full, duration: 0.8 }, 0)
      .fromTo('.tile', { clipPath: 'ellipse(120% 0% at 50% 0%)', y: 25 }, { clipPath: full, y: 0, duration: 0.8, stagger: 0.06 }, 0.15)
      .fromTo('.menu-links a', { clipPath: 'ellipse(30% 0% at 50% 0%)', y: 20 }, { clipPath: full, y: 0, duration: 0.6, stagger: 0.07, ease: 'back.out(1.2)' }, 0.3)
      .fromTo('.menu-strike path', { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.5 }, 0.8);
  }, { scope: root });

  useEffect(() => {
    lockScroll(open);
    const t = menu.current!;
    if (reducedMotion()) t.progress(open ? 1 : 0).pause();
    else if (open) t.timeScale(1).play();
    else t.timeScale(1.7).reverse();
  }, [open]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen(false); search.current?.showModal(); }
      if (e.key === 'Escape') setOpen(false);
    };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, []);

  const drift = contextSafe((e: React.MouseEvent) => {
    if (reducedMotion()) return;
    const y = (e.clientY / innerHeight - 0.5) * 10;
    gsap.to('.tiles > :nth-child(odd)', { yPercent: -y, duration: 1.6, ease: 'power2.out', overwrite: 'auto' });
    gsap.to('.tiles > :nth-child(even)', { yPercent: y, duration: 1.6, ease: 'power2.out', overwrite: 'auto' });
  });

  const hits = index.filter((r) => r.label.toLowerCase().includes(slowQuery.trim().toLowerCase())).slice(0, 8);
  const pick = (to: string) => { search.current?.close(); setQuery(''); jumpTo(to); };

  return (
    <div ref={root}>
      <header className="nav" data-tone={open ? 'dark' : tone}>
        <a className="wordmark" href="#hero" aria-label="Rakib Hassan, home"><span className="serif">Rakib</span><span>Hassan</span></a>
        <a className="nav-mark" href="#hero" tabIndex={-1} aria-hidden="true"><Monogram /></a>
        <div className="nav-end">
          <button type="button" className="square" onClick={() => search.current?.showModal()} aria-label="Search (Ctrl K)">
            <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="5.500" /><path d="m13.200 13.200 4 4" /></svg>
          </button>
          <button type="button" className="square theme" onClick={onToggleTheme} aria-label={isDark ? 'Use light theme' : 'Use dark theme'}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="6.500" /><path className="half" d="M10 3.500a6.500 6.500 0 0 1 0 13z" /></svg>
          </button>
          <details className="docs"><summary className="btn">CV</summary><ul>{documents.map((d) => <li key={d.url}><a href={d.url} download>{d.label}</a></li>)}</ul></details>
          <button type="button" className={`square ham ${open ? 'is-open' : ''}`} onClick={() => setOpen(!open)} aria-expanded={open} aria-controls="menu" aria-label={open ? 'Close menu' : 'Open menu'}><i /><i /></button>
        </div>
      </header>

      <div id="menu" className="menu" inert={!open} onMouseMove={drift} data-lenis-prevent>
        <Contours />
        <div className="tiles" aria-hidden="true">
          {TILES.map((t, i) => (
            <div key={t}><div className={`tile ${hover === i ? 'is-hot' : ''}`}>
              {t === 'portrait' ? <img src="/images/coat.webp" alt="" /> : t === 'mask' ? <img className="contain" src="/images/masked.webp" alt="" /> : <ProjectMark id={t} />}
            </div></div>
          ))}
        </div>
        <nav className="menu-links" aria-label="Main">
          {pages.map((p, i) => (
            <a key={p.id} href={`#${p.id}`} className={active === p.id ? 'is-current' : ''} aria-current={active === p.id ? 'location' : undefined}
              onMouseEnter={() => setHover(i % 4)} onMouseLeave={() => setHover(-1)}
              onClick={(e) => { e.preventDefault(); e.stopPropagation(); setOpen(false); onTravel(p.id); }}>
              {p.label}
              {active === p.id && <svg className="menu-strike" viewBox="0 0 200 20" preserveAspectRatio="none" aria-hidden="true"><path pathLength={1} d="M2 12C40 4 70 16 104 9s62 5 94-2" /></svg>}
            </a>
          ))}
        </nav>
        <div className="menu-social">{social.map((s) => <a key={s.name} href={s.url}><Roll text={s.name} /></a>)}</div>
      </div>

      <dialog ref={search} className="search" aria-label="Search" onClick={(e) => e.target === search.current && search.current.close()}>
        <form onSubmit={(e) => { e.preventDefault(); if (hits[0]) pick(hits[0].to); }}>
          <input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search projects, skills, sections" aria-label="Search projects, skills, sections" />
          <ul>{hits.map((r) => <li key={r.kind + r.label}><button type="button" onClick={() => pick(r.to)}><span>{r.label}</span><small>{r.kind}</small></button></li>)}</ul>
          {!hits.length && <p>Nothing matches “{query}”.</p>}
        </form>
      </dialog>
    </div>
  );
}
