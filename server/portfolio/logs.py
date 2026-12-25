"""One JSON line per event, and answer times grouped in the cache for the p95 figure."""
import json
import logging
import time

from django.core.cache import cache

STEPS = (10, 25, 50, 100, 200, 400, 800, 1600, 5000, 60000)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {"time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"), "level": record.levelname, "source": record.name, "event": record.getMessage(), **getattr(record, "data", {})}
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False)


def record_time(ms):
    key = f"ms:{int(time.time() // 3600)}:{next(s for s in STEPS if ms <= s or s == STEPS[-1])}"
    cache.add(key, 0, 90000)
    cache.incr(key)


def speed():
    """Typical and slowest-5% answer time of the last 24 hours, rounded up to the step it falls in."""
    hour = int(time.time() // 3600)
    keys = {f"ms:{h}:{s}": s for h in range(hour - 23, hour + 1) for s in STEPS}
    counts = dict.fromkeys(STEPS, 0)
    for k, n in cache.get_many(keys).items():
        counts[keys[k]] += n
    total, out = sum(counts.values()), {"p50": 0, "p95": 0, "total": sum(counts.values())}
    for name, share in (("p50", .5), ("p95", .95)):
        seen = 0
        for s, n in counts.items():
            seen += n
            if total and seen >= total * share:
                out[name] = s
                break
    return out
