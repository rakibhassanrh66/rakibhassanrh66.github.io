import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { SplitText } from 'gsap/SplitText';
import { useGSAP } from '@gsap/react';
import Lenis from 'lenis';
import 'lenis/dist/lenis.css';

gsap.registerPlugin(ScrollTrigger, SplitText, useGSAP);
export { gsap, ScrollTrigger, SplitText, useGSAP };

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

let lenis: Lenis | null = null;

/** One smooth scroller, driven by GSAP's ticker so WebGL, triggers and scroll share a frame. */
export function startScroll() {
  if (reducedMotion()) return () => {};
  const l = (lenis = new Lenis({ lerp: 0.11 }));
  l.on('scroll', ScrollTrigger.update);
  const raf = (t: number) => l.raf(t * 1000);
  gsap.ticker.add(raf);
  gsap.ticker.lagSmoothing(0);
  return () => {
    gsap.ticker.remove(raf);
    l.destroy();
    lenis = null;
  };
}

export const lockScroll = (locked: boolean) => {
  if (lenis) locked ? lenis.stop() : lenis.start();
  document.documentElement.style.overflow = locked ? 'hidden' : '';
};

export function jumpTo(id: string, immediate = false) {
  const el = document.getElementById(id);
  if (!el) return;
  if (lenis) lenis.scrollTo(el, { immediate, force: true, duration: 1.4 });
  else el.scrollIntoView();
  history.replaceState(null, '', `#${id}`);
}

/** Wires every [data-reveal] element: "bar" (highlighter lines), "oval" (rising characters). */
export function wireReveals(root: HTMLElement) {
  if (reducedMotion()) return;
  root.querySelectorAll<HTMLElement>('[data-reveal]').forEach((el) => {
    const oval = el.dataset.reveal === 'oval';
    const color = el.dataset.bar ?? 'var(--accent)';
    SplitText.create(el, {
      type: oval ? 'lines,words,chars' : 'lines',
      linesClass: 'line',
      autoSplit: true,
      onSplit: (split) => {
        const tl = gsap.timeline({ scrollTrigger: { trigger: el, start: 'top 88%', once: true } });
        (split.lines as HTMLElement[]).forEach((line, i) => {
          if (oval) {
            const chars = split.chars.filter((c) => line.contains(c));
            tl.fromTo(line, { clipPath: 'ellipse(20% 0% at 50% 100%)' }, { clipPath: 'ellipse(120% 140% at 50% 100%)', duration: 1.2, ease: 'power2.inOut' }, i * 0.12);
            tl.from(chars, { yPercent: 55, duration: 1.2, ease: 'power2.inOut', stagger: { amount: 0.18, from: 'center' } }, i * 0.12);
          } else {
            const bar = document.createElement('i');
            bar.className = 'reveal-bar';
            bar.style.background = color;
            line.append(bar);
            tl.fromTo(line, { clipPath: 'inset(0 100% 0 0)' }, { clipPath: 'inset(0 0% 0 0)', duration: 0.6, ease: 'power2.out' }, i * 0.13);
            tl.fromTo(bar, { scaleX: 1 }, { scaleX: 0, duration: 0.6, ease: 'power2.inOut' }, i * 0.13 + 0.3);
            tl.set(line, { clearProps: 'clipPath' }, i * 0.13 + 0.9);
          }
        });
        return tl;
      },
    });
  });
}
