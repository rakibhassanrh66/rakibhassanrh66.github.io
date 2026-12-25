import type { ReactNode } from 'react';

/** Label whose characters roll up one after another on hover or focus. */
export function Roll({ text }: { text: string }) {
  return (
    <span className="roll" aria-label={text} role="text">
      {[...text].map((c, i) => (
        <span key={i} aria-hidden="true" data-c={c} style={{ '--i': i } as React.CSSProperties}>{c === ' ' ? '\u00a0' : c}</span>
      ))}
    </span>
  );
}

export const Arrow = () => (
  <span className="arrow" aria-hidden="true">
    <svg viewBox="0 0 12 12"><path d="M2 10 10 2M3.5 2H10v6.5" /></svg>
    <svg viewBox="0 0 12 12"><path d="M2 10 10 2M3.5 2H10v6.5" /></svg>
  </span>
);

interface Props {
  label: string;
  href?: string;
  download?: string;
  onClick?: () => void;
  type?: 'button' | 'submit';
  disabled?: boolean;
  ghost?: boolean;
  icon?: ReactNode;
  className?: string;
}

export default function Btn({ label, href, download, onClick, type = 'button', disabled, ghost, icon = <Arrow />, className = '' }: Props) {
  const cls = `btn ${ghost ? 'btn-ghost' : ''} ${className}`;
  const body = (<><Roll text={label} />{icon}</>);
  if (!href) return <button type={type} className={cls} onClick={onClick} disabled={disabled}>{body}</button>;
  const out = href.startsWith('http');
  return (
    <a className={cls} href={href} download={download} onClick={onClick} {...(out && { target: '_blank', rel: 'noreferrer' })}>{body}</a>
  );
}
