import { createContext, useContext, useEffect, useState } from 'react';
import bundled from './content.json';

export interface Link { label: string; url: string }
export interface Project { id: string; mark: string; title: string; kind: string; summary: string; detail: string; stack: string[]; links: Link[] }
export interface Certificate { title: string; issuer: string; date: string; text: string; url: string; image: string }
export interface Stop { when: string; title: string; note: string; quote?: string; art: string }
export interface Post { title: string; date: string; body: string; image: string; url: string }
export interface Download { title: string; text: string; version: string; date: string; size: number; sha256: string; count: number; url: string }
export interface Detail { label: string; value: string; link: string }
export type Content = Omit<typeof bundled, 'profile' | 'projects' | 'certificates' | 'journey' | 'posts' | 'downloads' | 'more'> & {
  profile: Omit<typeof bundled.profile, 'details'> & { details?: Detail[] };
  projects: Project[]; certificates: Certificate[]; journey: Stop[]; posts: Post[]; downloads: Download[]; more: boolean;
};

/** Address of the Django backend. Empty means the site runs on the bundled content only. */
export const API = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '');
const initial = bundled as Content;
export const ContentContext = createContext<Content>(initial);
export const useContent = () => useContext(ContentContext);

/** Starts from the bundled copy, so the page never waits for the server, then takes the live version. */
export function useLiveContent() {
  const same = (c: Content) => JSON.stringify(c, (k, v) => (k === 'id' ? undefined : v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).filter(([, x]) => x !== '').sort()) : v));
  const [content, setContent] = useState(initial);
  useEffect(() => {
    if (!API) return;
    fetch(`${API}/api/content`, { signal: AbortSignal.timeout(8000) })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Content API answered ${r.status}`))))
      // An unchanged answer must not rebuild the page: that would restart animations and move the layout.
      .then((live: Content) => setContent((now) => (same(live) === same(now) ? now : live)))
      .catch((e) => console.warn('Using bundled content:', e.message));
  }, []);
  return content;
}

/** One technical record per page load (see /privacy.html). Skipped for visitors who send Global Privacy Control. */
export function reportVisit() {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean; connection?: { effectiveType?: string; downlink?: number; rtt?: number } };
  if (!API || nav.globalPrivacyControl) return;
  const c = nav.connection;
  nav.sendBeacon(`${API}/api/visit`, JSON.stringify({
    path: location.pathname, referrer: document.referrer, screen: `${screen.width}x${screen.height}`, language: nav.language,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone, network: c?.effectiveType ?? '', downlink: c?.downlink ?? null, rtt: c?.rtt ?? null,
  }));
}
