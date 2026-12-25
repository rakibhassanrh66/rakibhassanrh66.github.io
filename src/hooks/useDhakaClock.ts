import { useEffect, useState } from 'react';

const offset = (d: Date, timeZone: string) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric',
  }).formatToParts(d).map((x) => [x.type, Number(x.value)]));
  return Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - d.getTime()) / 9e5) / 4;
};

/** Current time in Dhaka and how far it is from the visitor. */
export function useDhakaClock() {
  const read = () => {
    const now = new Date();
    const diff = offset(now, 'Asia/Dhaka') - offset(now, Intl.DateTimeFormat().resolvedOptions().timeZone);
    return {
      time: now.toLocaleTimeString('en-GB', { timeZone: 'Asia/Dhaka', hour: '2-digit', minute: '2-digit' }),
      diff: diff === 0 ? 'Dhaka, same time as you' : `Dhaka, ${Math.abs(diff)}h ${diff > 0 ? 'ahead of' : 'behind'} you`,
    };
  };
  const [clock, set] = useState(read);
  useEffect(() => {
    const t = setInterval(() => set(read()), 10_000);
    return () => clearInterval(t);
  }, []);
  return clock;
}
