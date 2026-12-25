import { useRef } from 'react';
import { useContent } from '@/data/content';
import { gsap, ScrollTrigger, useGSAP } from '@/lib/motion';
import { Contours, Signature, WorkIcon } from '@/components/ui/Marks';
import Btn from '@/components/ui/Btn';

export default function Story() {
  const root = useRef<HTMLDivElement>(null);
  const { profile, focus, journey } = useContent();
  useGSAP(() => {
    const mm = gsap.matchMedia();
    mm.add('(min-width: 900px) and (prefers-reduced-motion: no-preference)', () => {
      const track = root.current!.querySelector<HTMLElement>('.track')!;
      const far = () => track.scrollWidth - innerWidth;
      // CSS sticky holds the scene. The section only has to be tall enough for the sideways distance.
      const section = root.current!.querySelector<HTMLElement>('.journey')!;
      const size = () => { section.style.height = `${far() + innerHeight}px`; };
      size();
      ScrollTrigger.addEventListener('refreshInit', size);
      const move = gsap.to(track, {
        x: () => -far(), ease: 'none',
        scrollTrigger: { trigger: '.journey', start: 'top top', end: 'bottom bottom', scrub: true, invalidateOnRefresh: true },
      });
      gsap.fromTo('.journey-pin', { '--tone': 0 }, { '--tone': 1, ease: 'none', scrollTrigger: { trigger: '.journey', start: 'top top', end: () => `+=${far() * 0.7}`, scrub: true, onUpdate: (t) => document.documentElement.classList.toggle('toned', t.progress > 0.5) } });
      gsap.utils.toArray<HTMLElement>('.stop').forEach((el) => {
        const art = el.querySelector('.art > *');
        if (art) gsap.fromTo(art, { xPercent: -7 }, { xPercent: 7, ease: 'none', scrollTrigger: { trigger: el, containerAnimation: move, start: 'left right', end: 'right left', scrub: true } });
        gsap.from(el, { clipPath: 'inset(0 0 100% 0)', duration: 1, ease: 'power3.inOut', scrollTrigger: { trigger: el, containerAnimation: move, start: 'left 92%' } });
      });
      return () => { ScrollTrigger.removeEventListener('refreshInit', size); section.style.height = ''; };
    });
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      const s = { trigger: '.split', start: 'top bottom', end: 'bottom bottom', scrub: true };
      gsap.from('.split-img.is-l img', { x: '-22vw', ease: 'power2.out', scrollTrigger: s });
      gsap.from('.split-img.is-r img', { x: '22vw', ease: 'power2.out', scrollTrigger: { ...s } });
      gsap.from('.split-col.is-l', { x: '-6vw', ease: 'none', scrollTrigger: { ...s } });
      gsap.from('.split-col.is-r', { x: '6vw', ease: 'none', scrollTrigger: { ...s } });
    });
  }, { scope: root, dependencies: [journey], revertOnUpdate: true });

  return (
    <div ref={root}>
      <section id="about" className="statement" data-nav="dark">
        <Contours />
        <p className="statement-text" data-reveal="bar">
          {profile.statement.split('*').map((t, i) => (i % 2 ? <em key={i}>{t}</em> : t))}
        </p>
        <p className="statement-note" data-reveal="bar">{profile.summary}</p>
      </section>

      <section id="focus" className="focus" data-nav="dark">
        <header className="section-head">
          <h2><span data-reveal="oval">What I work on</span><span className="serif accent" data-reveal="oval">right now</span></h2>
          <img src="/images/jacket.webp" alt="Rakib Hassan in a beige jacket inside a modern building" loading="lazy" />
        </header>
        <ul>{focus.map((f) => (
          <li key={f.title}><WorkIcon id={f.icon} /><h3>{f.title}</h3><p className="problem">{f.problem}</p><p>{f.text}</p><p className="tools">{f.tools.join(', ')}</p></li>
        ))}</ul>
      </section>

      <section className="journey" id="journey" data-nav="tone" aria-label="Journey">
        <div className="journey-pin">
          <Contours />
          <div className="track">
            {journey.map((s, i) => (
              <article key={i} className={`stop stop-${i % 4} ${s.art === 'mask' || s.art === 'jacket' ? 'is-tall' : ''} ${s.quote ? 'is-quote' : ''}`}>
                {s.quote ? (<><p className="serif">{s.quote.replace(/\.*$/, '.')}</p><Signature /></>) : (<>
                  <p className="when">{s.when}</p>
                  {s.art && <div className={`art art-${s.art}`}>
                    {s.art === 'mask' && <img src="/images/masked.webp" alt="" loading="lazy" />}
                    {s.art === 'jacket' && <img src="/images/coat.webp" alt="Rakib Hassan in a dark coat" loading="lazy" />}
                    {s.art === 'grid' && <img src="/images/hero-bg.webp" alt="" loading="lazy" />}
                    {s.art === 'network' && <Contours />}
                  </div>}
                  <h3>{s.title}</h3>
                  <p className="note">{s.note}</p>
                </>)}
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="split" data-nav="light">
        <div className="split-img is-l"><img src="/images/mask.webp" alt="" /></div>
        <div className="split-col is-l">
          <h2><span className="serif" data-reveal="oval">I defend</span><span data-reveal="oval">networks</span></h2>
          <p>{profile.defend}</p>
          <Btn label="Security skills" href="#skills" />
        </div>
        <div className="split-col is-r">
          <h2><span className="serif" data-reveal="oval">I build</span><span data-reveal="oval">systems</span></h2>
          <p>{profile.build}</p>
          <Btn label="See projects" href="#projects" />
        </div>
        <div className="split-img is-r"><img src="/images/profile-cut.webp" alt="" /></div>
      </section>
    </div>
  );
}
