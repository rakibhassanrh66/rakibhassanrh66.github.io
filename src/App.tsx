import { useCallback, useEffect, useRef, useState } from 'react';
import HeroSection from '@/components/hero/HeroSection';
import Navigation from '@/components/layout/Navigation';
import Footer from '@/components/layout/Footer';
import Story from '@/components/sections/Story';
import Work from '@/components/sections/Work';
import Certificates from '@/components/sections/Certificates';
import Updates from '@/components/sections/Updates';
import Contact from '@/components/sections/Contact';
import { Monogram } from '@/components/ui/Marks';
import { ContentContext, reportVisit, useLiveContent } from '@/data/content';
import { useTheme } from '@/hooks/useTheme';
import { gsap, jumpTo, lockScroll, reducedMotion, ScrollTrigger, startScroll, useGSAP, wireReveals } from '@/lib/motion';

export default function App() {
  const { toggleTheme, isDark, theme } = useTheme();
  const content = useLiveContent();
  const root = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState('hero');
  const [tone, setTone] = useState('auto');
  const [staged, setStaged] = useState(false);
  const [ready, setReady] = useState(false);
  const onStage = useCallback(() => setStaged(true), []);

  useEffect(startScroll, []);
  useEffect(reportVisit, []);

  // The curtain lifts once the WebGL portrait can draw; 6 s is the ceiling on slow links.
  useEffect(() => {
    if (staged) return setReady(true);
    const t = setTimeout(() => setReady(true), 6000);
    return () => clearTimeout(t);
  }, [staged]);

  useGSAP(() => {
    wireReveals(root.current!);
    // Nav tone and current section follow whatever sits under the header.
    gsap.utils.toArray<HTMLElement>('[data-nav]').forEach((el) => {
      const enter = () => { setTone(el.dataset.nav!); if (el.id && el.id !== 'journey') setActive(el.id); };
      ScrollTrigger.create({ trigger: el, start: 'top 46px', end: 'bottom 46px', refreshPriority: -1, onEnter: enter, onEnterBack: enter });
    });
    document.fonts.ready.then(() => ScrollTrigger.refresh());
  }, { scope: root, dependencies: [content], revertOnUpdate: true });

  const { contextSafe } = useGSAP(() => {
    if (!ready) return;
    gsap.timeline({ onComplete: () => { if (location.hash.length > 1) jumpTo(location.hash.slice(1), true); } })
      .to('.curtain', { clipPath: 'ellipse(130% 0% at 50% 0%)', duration: reducedMotion() ? 0 : 1, ease: 'power3.inOut' })
      .set('.curtain', { visibility: 'hidden' });
  }, { scope: root, dependencies: [ready] });

  /** Menu travel: accent curtain rises, page jumps underneath, curtain leaves through the top. */
  const travel = contextSafe((id: string) => {
    if (reducedMotion()) return jumpTo(id, true);
    gsap.timeline()
      .set('.curtain', { visibility: 'visible', clipPath: 'ellipse(130% 0% at 50% 100%)' })
      .to('.curtain', { clipPath: 'ellipse(130% 130% at 50% 100%)', duration: 0.7, ease: 'power3.inOut' })
      .fromTo('.curtain path', { strokeDashoffset: 160 }, { strokeDashoffset: 0, duration: 0.6, ease: 'power2.inOut' }, 0.35)
      .add(() => { lockScroll(false); jumpTo(id, true); })
      .set('.curtain', { clipPath: 'ellipse(130% 130% at 50% 0%)' })
      .to('.curtain', { clipPath: 'ellipse(130% 0% at 50% 0%)', duration: 0.8, ease: 'power3.inOut' }, '+=0.1')
      .set('.curtain', { visibility: 'hidden' });
  });

  // Every in-page link shares one smooth scroll path.
  const onClick = (e: React.MouseEvent) => {
    const a = (e.target as Element).closest<HTMLAnchorElement>('a[href^="#"]');
    if (!a || e.metaKey || e.ctrlKey) return;
    e.preventDefault();
    jumpTo(a.hash.slice(1));
  };

  return (
    <ContentContext value={content}>
    <div ref={root} onClick={onClick}>
      <a className="skip" href="#about">Skip to content</a>
      <div className="curtain" aria-hidden="true"><Monogram /></div>
      <Navigation isDark={isDark} onToggleTheme={toggleTheme} active={active} tone={tone} onTravel={travel} />
      <main>
        <HeroSection theme={theme} ready={ready} onStage={onStage} />
        <Story />
        <Work />
        <Certificates />
        <Updates />
        <Contact />
      </main>
      <Footer />
    </div>
    </ContentContext>
  );
}
