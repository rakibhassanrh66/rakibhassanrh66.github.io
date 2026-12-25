import { useRef, useState, type FormEvent } from 'react';
import { API, useContent } from '@/data/content';
import Btn from '@/components/ui/Btn';

type Status = 'idle' | 'sending' | 'sent' | 'error';
const LABEL: Record<Status, string> = { idle: 'Send message', sending: 'Sending', sent: 'Message sent', error: 'Try again' };
const MAX = 5 * 1024 * 1024;

export default function Contact() {
  const { profile } = useContent();
  const form = useRef<HTMLFormElement>(null);
  const key = useRef(crypto.randomUUID()); // the server ignores a second copy with the same key
  const [status, setStatus] = useState<Status>('idle');
  const [note, setNote] = useState('');
  const [shown, setShown] = useState('');

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const data = new FormData(form.current!);
    const file = data.get('file') as File | null;
    if (file && file.size > MAX) { setStatus('error'); setNote('The file is larger than 5 MB. Choose a smaller one.'); return; }
    if (!file?.size) data.delete('file');
    data.set('key', key.current);
    // Show the message at once and free the form. If sending fails, everything comes back for another try.
    const typed = { name: String(data.get('name')), email: String(data.get('email')), message: String(data.get('message')) };
    setShown(typed.message);
    setStatus('sending');
    try {
      // Without the Django backend, the older mail function takes text only.
      const plain = { name: data.get('name'), email: data.get('email'), message: data.get('message') };
      const res = API
        ? await fetch(`${API}/api/messages`, { method: 'POST', body: data, signal: AbortSignal.timeout(75_000) })
        : await fetch('/api/contact', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(plain) });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? `Server answered ${res.status}`);
      form.current!.reset();
      key.current = crypto.randomUUID();
      setStatus('sent');
      setNote('');
    } catch (err) {
      console.error(err);
      setShown('');
      setStatus('error');
      setNote('The message was not sent. Your text is still in the form.');
    }
  };

  return (
    <section id="contact" className="contact" data-nav="light">
      <header className="section-head">
        <h2><span data-reveal="oval">Start a</span><span className="serif" data-reveal="oval">conversation</span></h2>
        <ul className="reach">
          <li><a href={`mailto:${profile.email}`}>{profile.email}</a></li>
          <li><a href={`tel:${profile.phone.replace(/\s/g, '')}`}>{profile.phone}</a></li>
          <li>{profile.address}</li>
          {profile.details?.map((d) => <li key={d.label}>{d.label}: {d.link ? <a href={d.link}>{d.value || d.link}</a> : d.value}</li>)}
        </ul>
      </header>
      <form ref={form} onSubmit={submit}>
        <label><span>Name</span><input name="name" required maxLength={120} autoComplete="name" /></label>
        <label><span>Email</span><input name="email" required type="email" autoComplete="email" /></label>
        <label className="wide"><span>Message</span><textarea name="message" required maxLength={5000} rows={4} /></label>
        <input className="trap" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" />
        {API && <label className="wide file"><span>Attachment, optional</span><input type="file" name="file" accept=".pdf,.doc,.docx,.csv,.txt,.png,.jpg,.jpeg" /><small>PDF, Word, CSV, text or image, up to 5 MB. Files are checked for malware. If the check finds nothing on record, the file itself stays private.</small></label>}
        {shown && <blockquote className={`wide sent ${status}`}><p>{shown}</p><small>{status === 'sent' ? 'Delivered' : 'Sending'}</small></blockquote>}
        <div className="form-end">
          <Btn type="submit" label={LABEL[status]} disabled={status === 'sending'} />
          <p role="status">
            {status === 'sent' && 'Thank you. I will reply by email.'}
            {status === 'error' && <>{note} <a href={`mailto:${profile.email}`}>Email me instead</a>.</>}
          </p>
        </div>
      </form>
    </section>
  );
}
