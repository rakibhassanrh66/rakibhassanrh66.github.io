import { useEffect, useRef, useState } from 'react';
import { useContent } from '@/data/content';
import type { PortraitStage, StageTheme } from '@/gl/PortraitStage';
import { gsap, reducedMotion, ScrollTrigger, useGSAP } from '@/lib/motion';
import { Signature } from '@/components/ui/Marks';
import { useDhakaClock } from '@/hooks/useDhakaClock';

interface Props { theme: StageTheme; ready: boolean; onStage: () => void }

export default function HeroSection({ theme, ready, onStage }: Props) {
  const root = useRef<HTMLElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState<PortraitStage | null>(null);
  const [failed, setFailed] = useState(false);
  const [suited, setSuited] = useState(false);
  const clock = useDhakaClock();
  const { profile } = useContent();
  const first = useRef(theme);

  useEffect(() => {
    let live: PortraitStage | null = null;
    let gone = false;
    import('@/gl/PortraitStage')
      .then((m) => m.PortraitStage.create(host.current!, first.current, reducedMotion()))
      .then((s) => {
        if (gone) return s.dispose();
        live = s;
        if (import.meta.env.DEV) Object.assign(window, { __stage: s });
        setStage(s);
      })
      .catch((e) => {
        console.error('Portrait WebGL unavailable, showing the photo instead:', e);
        if (!gone) setFailed(true);
      })
      .finally(() => { if (!gone) onStage(); });
    return () => { gone = true; live?.dispose(); };
  }, [onStage]);

  useEffect(() => stage?.setTheme(theme), [stage, theme]);

  useGSAP(() => {
    if (!stage || !ready) return;
    gsap.to(stage.state, { reveal: 1, duration: reducedMotion() ? 0 : 1.6, ease: 'power2.inOut' });
  }, [stage, ready]);

  useGSAP(() => {
    if (stage) gsap.to(stage.state, { wipe: suited ? 1 : 0, duration: reducedMotion() ? 0 : suited ? 1.5 : 1, ease: 'expo.inOut', overwrite: 'auto' });
  }, [stage, suited]);

  // Scroll: the full-bleed portrait folds into a framed picture over the running headline.
  useGSAP(() => {
    const scrub = { trigger: root.current, start: 'top top', end: 'bottom bottom', scrub: true };
    const tl = gsap.timeline({ scrollTrigger: scrub, defaults: { ease: 'power1.inOut' } });
    tl.fromTo('.hero-frame', { scale: 1, borderRadius: 0 }, { scale: () => (innerWidth < 768 ? 0.7 : 0.52), borderRadius: 28, duration: 1 }, 0)
      .to('.hero-ui', { autoAlpha: 0, y: -30, duration: 0.25 }, 0)
      .fromTo('.hero-signature path', { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.45, stagger: 0.3, ease: 'none' }, 0.55);
    ScrollTrigger.create({ trigger: root.current, start: '14% top', end: 'bottom top', toggleClass: { targets: document.documentElement, className: 'folded' } });
    if (stage) {
      tl.to(stage.state, { filter: 1, duration: 0.8 }, 0.1);
      tl.to(stage.state, { intensity: 0, duration: 0.15 }, 0.3);
    }
    gsap.to('.hero-marquee > div', { xPercent: -50, duration: 26, repeat: -1, ease: 'none' });
    gsap.fromTo('.hero-marquee', { x: '8vw' }, { x: '-8vw', ease: 'none', scrollTrigger: scrub });
  }, { scope: root, dependencies: [stage], revertOnUpdate: true });

  const words = (
    <span aria-hidden="true">{[...profile.tagline.split(/(?<=\.)\s+/), profile.role + '.'].map((t, i) => (i % 2 ? <em key={t}>{t} </em> : <b key={t}>{t} </b>))}&nbsp;</span>
  );

  return (
    <section id="hero" ref={root} className="hero" data-nav="auto">
      <div className="hero-pin">
        <div className="hero-marquee" aria-hidden="true"><div>{words}{words}</div></div>
        <div className="hero-frame">
          <div ref={host} className="hero-gl" role="img" aria-label="Portrait of Rakib Hassan. Moving the pointer reveals a 3D security mask." />
          {failed && <img className="hero-fallback" src="/images/portrait-cut.webp" alt="Rakib Hassan" />}
        </div>
        <Signature className="hero-signature" />
        <div className="hero-ui">
          <h1><span className="serif">Rakib</span> <span>Hassan</span></h1>
          <div className="hero-role"><p>{profile.role}</p><p>{profile.location}</p></div>
          <div className="id-card">
            <svg viewBox="0 0 220 132" preserveAspectRatio="none" aria-hidden="true"><path d="M1 24a10 10 0 0 1 10-10h86c14 0 16-13 30-13h82a10 10 0 0 1 10 10v110a10 10 0 0 1-10 10H11a10 10 0 0 1-10-10z" /></svg>
            <small>Local time</small>
            <strong>{clock.time}</strong>
            <span>{clock.diff}</span>
          </div>
          <button type="button" className="suit-toggle" aria-pressed={suited} onClick={() => setSuited((s) => !s)}>
            <i aria-hidden="true" /><span>{suited ? 'Mask off' : 'Mask on'}</span>
          </button>
        </div>
      </div>
      <p className="sr-only">{profile.tagline}</p>
    </section>
  );
}
