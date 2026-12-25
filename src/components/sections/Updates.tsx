import { useContent } from '@/data/content';
import Btn from '@/components/ui/Btn';

const size = (b: number) => (b < 1024 * 1024 ? `${Math.max(1, Math.round(b / 1024))} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`);

/** Posts and files published from the admin panel. Hidden until there is something to show. */
export default function Updates() {
  const { posts, downloads } = useContent();
  if (!posts.length && !downloads.length) return null;
  return (
    <section id="updates" className="updates" data-nav="dark">
      <header className="section-head"><h2><span>Posts and</span><span className="serif accent">downloads</span></h2></header>
      <div className={posts.length && downloads.length ? 'updates-pair' : ''}>
        {posts.length > 0 && <div className="posts">{posts.map((p) => (
          <article key={p.title + p.date}>
            {p.image && <img src={p.image} alt="" loading="lazy" />}
            <small>{p.date}</small><h3>{p.title}</h3><p>{p.body}</p>
            {p.url && <Btn ghost label="Open link" href={p.url} />}
          </article>
        ))}</div>}
        {downloads.length > 0 && <ul className="downloads">{downloads.map((d) => (
          <li key={d.url}>
            <h3>{d.title}{d.version && <span>{d.version}</span>}</h3><p>{d.text}</p>
            <small>{d.date}, {size(d.size)}, {d.count} {d.count === 1 ? 'download' : 'downloads'}</small>
            <Btn label="Download" href={d.url} />
            <details><summary>SHA-256 checksum</summary><code>{d.sha256}</code></details>
          </li>
        ))}</ul>}
      </div>
    </section>
  );
}
