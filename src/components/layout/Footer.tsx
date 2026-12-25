import { useRef } from 'react';
import { useContent } from '@/data/content';
import { gsap, useGSAP } from '@/lib/motion';
import Btn, { Roll } from '@/components/ui/Btn';
import { Contours, Signature } from '@/components/ui/Marks';
import { PAGES } from '@/components/layout/Navigation';

export default function Footer() {
  const root = useRef<HTMLElement>(null);
  const { profile, social, documents } = useContent();
  useGSAP(() => {
    gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
      const s = { trigger: root.current, start: 'top 70%', end: 'bottom bottom', scrub: true };
      gsap.from('.footer-bust', { yPercent: 45, ease: 'none', scrollTrigger: s });
      gsap.fromTo('.footer .signature path', { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 1.1, stagger: 0.8, ease: 'power1.inOut', scrollTrigger: { trigger: '.footer-line', start: 'top 80%' } });
    });
  }, { scope: root });
  return (
    <footer ref={root} className="footer">
      <div className="footer-panel" data-nav="dark">
        <svg className="footer-notch" viewBox="0 0 420 44" aria-hidden="true"><path d="M0 44C60 44 62 0 118 0h184c56 0 58 44 118 44Z" /></svg>
        <Contours />
        <div className="footer-line">
          <Signature />
          <p><span data-reveal="oval">Always <em>watching</em></span><span data-reveal="oval">the <em>perimeter.</em></span></p>
        </div>
        <nav className="footer-col is-l" aria-label="Pages"><small>Pages</small>
          {PAGES.map((p) => <a key={p.id} href={`#${p.id}`}><Roll text={p.label} /></a>)}
        </nav>
        <nav className="footer-col is-r" aria-label="Elsewhere"><small>Elsewhere</small>
          {social.map((s) => <a key={s.name} href={s.url} {...(s.url.startsWith('http') && { target: '_blank', rel: 'noreferrer' })}><Roll text={s.name} /></a>)}
          {documents.map((d) => <a key={d.url} href={d.url} download><Roll text={d.label} /></a>)}
          <a href="/privacy.html"><Roll text="Privacy" /></a>
        </nav>
        <img className="footer-bust" src="/images/masked.webp" alt="" loading="lazy" />
        <Btn className="footer-cta" label="Hire me" href={`mailto:${profile.email}?subject=Hiring%20Inquiry`} />
        <div className="footer-end"><span>© {new Date().getFullYear()} {profile.name}. Generis occidio.</span><span>{profile.location}</span></div>
      </div>
    </footer>
  );
}
