import asyncio, os, time
from contextlib import asynccontextmanager
from datetime import date, timedelta
import requests, httpx
from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from common import AIRPORTS, routes

MODE = os.getenv('MODE', 'sync')
PROVIDERS = ['p1', 'p2', 'p3']
QUERY = text('SELECT * FROM flights WHERE departure >= :start AND departure < :end')

def params(day):
    return dict(start=day, end=day+timedelta(days=1))
def serialize(rows):
    return [dict(r, departure=r['departure'].isoformat(), arrival=r['arrival'].isoformat()) for r in rows]

@asynccontextmanager
async def lifespan(app):
    if MODE == 'async':
        app.state.engine = create_async_engine(os.environ['DB_ASYNC'], pool_size=10, max_overflow=10)
        app.state.client = httpx.AsyncClient(limits=httpx.Limits(max_connections=300, max_keepalive_connections=100))
    else:
        app.state.engine = create_engine(os.environ['DB_SYNC'], pool_size=10, max_overflow=10)
    try:
        yield
    finally:
        if MODE == 'async':
            await app.state.client.aclose()
            await app.state.engine.dispose()
        else:
            app.state.engine.dispose()
app = FastAPI(lifespan=lifespan)

def load_sync(day):
    with app.state.engine.connect() as conn:
        return serialize(conn.execute(QUERY, params(day)).mappings().all())
async def load_async(day):
    async with app.state.engine.connect() as conn:
        result = await conn.execute(QUERY, params(day))
        return serialize(result.mappings().all())

def fetch_sync(name, day):
    deadline = time.monotonic()+2
    for attempt in range(2):
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            break
        try:
            r = requests.get(f'http://{name}:8000/flights', params={'date': str(day)}, timeout=remaining)
            r.raise_for_status()
            return r.json() if time.monotonic() <= deadline else None
        except requests.Timeout:
            break
        except requests.RequestException:
            if attempt == 0 and deadline-time.monotonic() > .2:
                time.sleep(.2)
            else:
                break
    return None

async def fetch_async(name, day):
    try:
        async with asyncio.timeout(2):
            for attempt in range(2):
                try:
                    r = await app.state.client.get(f'http://{name}:8000/flights', params={'date': str(day)}, timeout=None)
                    r.raise_for_status()
                    return r.json()
                except httpx.HTTPError:
                    if attempt == 0:
                        await asyncio.sleep(.2)
                    else:
                        return None
    except TimeoutError:
        return None

def validate(origin, destination):
    if origin not in AIRPORTS or destination not in AIRPORTS or origin == destination:
        raise HTTPException(400, 'Invalid airports')

def response(local, results, origin, destination, start):
    failed = [name for name, result in zip(PROVIDERS, results) if result is None]
    if not local and len(failed) == 3:
        raise HTTPException(503, detail={'message': 'Search temporarily unavailable', 'failed_providers': failed, 'processing_ms': round((time.perf_counter()-start)*1000, 2)})
    flights = local + [f for result in results if result is not None for f in result]
    found = routes(flights, origin, destination)
    return dict(routes=found, failed_providers=failed, processing_ms=round((time.perf_counter()-start)*1000, 2))

def search_sync(origin, destination, day):
    start = time.perf_counter()
    validate(origin, destination)
    local = load_sync(day)
    results = [fetch_sync(p, day) for p in PROVIDERS]
    return response(local, results, origin, destination, start)

if MODE == 'sync':
    @app.get('/search')
    def search(origin: str, destination: str, date: date):
        return search_sync(origin, destination, date)
    @app.get('/health')
    def health():
        return {'status': 'ok'}
elif MODE == 'blocking':
    @app.get('/search')
    async def search(origin: str, destination: str, date: date):
        return search_sync(origin, destination, date)
    @app.get('/health')
    async def health():
        return {'status': 'ok'}
else:
    @app.get('/search')
    async def search(origin: str, destination: str, date: date):
        start = time.perf_counter()
        validate(origin, destination)
        local, *results = await asyncio.gather(load_async(date), *(fetch_async(p, date) for p in PROVIDERS))
        return response(local, results, origin, destination, start)
    @app.get('/health')
    async def health():
        return {'status': 'ok'}
