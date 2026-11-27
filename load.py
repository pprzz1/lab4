import argparse, asyncio, csv, math, random, time
from pathlib import Path
from datetime import timedelta
import httpx
from common import AIRPORTS, START

def stats(rows, duration):
    values = sorted(t for t, _ in rows)
    def p(q):
        return round(values[max(0, math.ceil(len(values)*q)-1)], 2) if values else 0
    return dict(count=len(rows), rps=round(len(rows)/duration, 2), p50=p(.5), p95=p(.95), p99=p(.99), max_ms=p(1), errors_pct=round(100*sum(e for _, e in rows)/len(rows), 2) if rows else 0)

async def run(a):
    rng = random.Random(42)
    intervals = random.Random(43)
    data = {'search': [], 'health': []}
    limits = httpx.Limits(max_connections=500, max_keepalive_connections=100)
    async with httpx.AsyncClient(base_url=a.url, timeout=30, limits=limits) as client:
        start = time.monotonic()
        end = start+a.warmup+a.duration
        async def request(kind, scheduled, params=None):
            error = False
            try:
                r = await client.get('/'+kind, params=params)
                error = r.status_code >= 400
            except httpx.HTTPError:
                error = True
            if start+a.warmup <= scheduled < end:
                data[kind].append(((time.monotonic()-scheduled)*1000, error))
        def query():
            origin, destination = rng.sample(AIRPORTS, 2)
            return dict(origin=origin, destination=destination, date=str(START+timedelta(days=rng.randrange(120))))
        async def worker():
            while time.monotonic() < end:
                await request('search', time.monotonic(), query())
        async def arrivals(kind, interval):
            tasks = []
            target = start
            while target < end:
                await asyncio.sleep(max(0, target-time.monotonic()))
                tasks.append(asyncio.create_task(request(kind, target, query() if kind=='search' else None)))
                target += interval()
            await asyncio.gather(*tasks)
        workload = asyncio.gather(*(worker() for _ in range(a.clients))) if a.clients else arrivals('search', lambda: intervals.expovariate(a.rate))
        await asyncio.gather(workload, arrivals('health', lambda: .1))
    s, h = (stats(data[k], a.duration) for k in ('search','health'))
    row = dict(version=a.version, mode=f'C={a.clients}' if a.clients else f'R={a.rate:g}', **s, **{'health_'+k:v for k,v in h.items()})
    print(row, flush=True)
    if a.output:
        path = Path(a.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists()
        with path.open('a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(row))
            if new: writer.writeheader()
            writer.writerow(row)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument('--clients', type=int)
    m.add_argument('--rate', type=float)
    p.add_argument('--duration', type=int, default=60)
    p.add_argument('--warmup', type=int, default=10)
    p.add_argument('--url', default='http://localhost:8000')
    p.add_argument('--version', default='sync')
    p.add_argument('--output')
    asyncio.run(run(p.parse_args()))
