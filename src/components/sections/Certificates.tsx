import { useRef, useState } from 'react';
import { useContent, type Certificate } from '@/data/content';
import { lockScroll } from '@/lib/motion';
import Btn from '@/components/ui/Btn';

/** Certificate records. The original scan opens when one has been added in the admin panel. */
export default function Certificates() {
  const { certificates } = useContent();
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState<Certificate | null>(null);
  const show = (c: Certificate) => { setOpen(c); dialog.current?.showModal(); lockScroll(true); };
  return (
    <section id="certificates" className="certificates" data-nav="light">
      <header className="section-head">
        <h2><span data-reveal="oval">Training and</span><span className="serif" data-reveal="oval">certificates</span></h2>
        <p data-reveal="bar">National, government and vendor training in network and system security.</p>
      </header>
      <ul className="cert-grid">{certificates.map((c) => (
        <li key={c.title}>
          <button type="button" className="cert" onClick={() => show(c)}>
            <strong>{c.title}</strong><span>{c.issuer}</span>{c.date && <small>{c.date}</small>}
          </button>
        </li>
      ))}</ul>
      <dialog ref={dialog} className="sheet" data-lenis-prevent aria-labelledby="cert-title" onClose={() => lockScroll(false)} onClick={(e) => e.target === dialog.current && dialog.current.close()}>
        {open && <div className="cert-view">
          {open.image && <img src={open.image} alt={`Certificate: ${open.title}`} />}
          <h3 id="cert-title">{open.title}</h3>
          <p>{open.issuer}{open.date && `, ${open.date}`}</p><p>{open.text}</p>
          <div>{open.url && <Btn label="Verify with issuer" href={open.url} />}<Btn ghost label="Close" icon={null} onClick={() => dialog.current?.close()} /></div>
        </div>}
      </dialog>
    </section>
  );
}
