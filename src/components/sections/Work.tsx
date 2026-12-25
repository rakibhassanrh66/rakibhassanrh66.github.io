import { useRef, useState } from 'react';
import { useContent, type Project } from '@/data/content';
import { gsap, lockScroll, ScrollTrigger, useGSAP } from '@/lib/motion';
import { ProjectMark, WorkIcon } from '@/components/ui/Marks';
import Btn, { Roll } from '@/components/ui/Btn';

export default function Work() {
  const root = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const { projects, skills, awards } = useContent();
  const [open, setOpen] = useState<Project>(projects[0]);
  const show = (p: Project) => { setOpen(p); dialog.current?.showModal(); lockScroll(true); };

  useGSAP(() => {
    const mm = gsap.matchMedia();
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.fromTo('.visor', { clipPath: 'ellipse(75% 0% at 50% 0%)' }, { clipPath: 'ellipse(75% 100% at 50% 0%)', ease: 'none', scrollTrigger: { trigger: '.visor', start: 'top bottom', end: 'bottom center', scrub: true } });
      gsap.from('.skill-group', { y: 60, autoAlpha: 0, duration: 0.9, ease: 'power3.out', stagger: 0.08, scrollTrigger: { trigger: '.skill-grid', start: 'top 82%' } });
      const run = gsap.to('.belt > div', { xPercent: -50, duration: 32, repeat: -1, ease: 'none' });
      gsap.fromTo('.belt', { x: 0 }, { x: '-10vw', ease: 'none', scrollTrigger: { trigger: '.belt', start: 'top bottom', end: 'bottom top', scrub: true, onUpdate: (s) => { run.timeScale(s.direction); } } });
      run.totalTime(320);
    });
    gsap.utils.toArray<HTMLElement>('.card').forEach((el) => ScrollTrigger.create({ trigger: el, start: 'top 90%', end: 'bottom 10%', toggleClass: 'in-view' }));
    mm.add('(min-width: 900px) and (prefers-reduced-motion: no-preference)', () => {
      gsap.utils.toArray<HTMLElement>('.card-slot').forEach((el, i) => {
        if (i % 3) gsap.fromTo(el, { y: (i % 3) * 90 }, { y: 0, ease: 'none', scrollTrigger: { trigger: '.cards', start: 'top bottom', end: 'bottom 70%', scrub: true } });
      });
    });
  }, { scope: root, dependencies: [projects, skills], revertOnUpdate: true });

  const names = skills.slice(0, 5).flatMap((s) => s.items.slice(0, 4).map((i) => i.name));
  return (
    <div ref={root}>
      <section id="projects" className="projects" data-nav="dark">
        <header className="section-head">
          <h2><span data-reveal="oval">Things</span><span className="serif accent" data-reveal="oval">I have built</span></h2>
          <p data-reveal="bar">Some are finished products and some are experiments. Open a card to see what it does and how it is built.</p>
        </header>
        <div className="cards">
          {projects.map((p) => (
            <div className="card-slot" key={p.id}>
              <button type="button" className="card" onClick={() => show(p)}>
                <svg className="card-line" viewBox="0 0 400 420" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M14 1h372a13 13 0 0 1 13 13v392a13 13 0 0 1-13 13H214c-22 0-24-46-50-46H14a13 13 0 0 1-13-13V14A13 13 0 0 1 14 1Z" />
                </svg>
                <ProjectMark id={p.mark} />
                <span className="card-name">{p.title.replace(/ \(.*/, '').split(' ').map((w) => <Roll key={w} text={w} />)}</span>
                <span className="card-kind">{p.kind}</span>
              </button>
              <p className="card-note">{p.summary}</p>
            </div>
          ))}
        </div>
      </section>
      <div className="visor-wrap"><div className="visor" /></div>

      <section id="skills" className="skills" data-nav="light">
        <header className="section-head">
          <h2><span data-reveal="oval">Skills, and</span><span className="serif" data-reveal="oval">where I used them</span></h2>
        </header>
        <div className="skill-grid">
          {skills.map(({ group, icon, items }) => (
            <div className="skill-group" key={group}><h3><WorkIcon id={icon} />{group}</h3><ul>{items.map((s) => <li key={s.name}><strong>{s.name}</strong><span>{s.proof}</span></li>)}</ul></div>
          ))}
        </div>
        <div className="belt" aria-hidden="true"><div>{[...names, ...names].map((n, i) => <span key={i}>{n}</span>)}</div></div>
        <div className="certs">
          <h3 className="serif" data-reveal="bar">Classes, prizes and volunteering</h3>
          <ul>{awards.map((a) => <li key={a.title}><strong>{a.title}</strong><span>{a.year}</span><p>{a.text}</p></li>)}</ul>
        </div>
      </section>

      <dialog ref={dialog} className="sheet" data-lenis-prevent aria-labelledby="sheet-title" onClose={() => lockScroll(false)}
        onClick={(e) => e.target === dialog.current && dialog.current.close()}>
        <div className="sheet-body">
          <ProjectMark id={open.mark} />
          <div>
            <h3 id="sheet-title">{open.title}</h3>
            <p>{open.detail}</p>
            <ul className="tags">{open.stack.map((t) => <li key={t}>{t}</li>)}</ul>
            {open.links.map((l) => <Btn key={l.url} label={l.label} href={l.url} />)}
            <Btn ghost label="Close" onClick={() => dialog.current?.close()} icon={null} />
          </div>
        </div>
      </dialog>
    </div>
  );
}
