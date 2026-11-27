import asyncio, os, random
from datetime import date
from fastapi import FastAPI, HTTPException
from common import generate
app = FastAPI()
@app.get('/health')
async def health():
    return {'status': 'ok'}
@app.get('/flights')
async def flights(date: date):
    delay = float(os.environ['DELAY'])
    r = random.random()
    error = r < float(os.environ['ERROR'])
    slow = float(os.environ['ERROR']) <= r < float(os.environ['ERROR']) + float(os.environ['SLOW'])
    await asyncio.sleep(3 if slow else delay * random.uniform(.7, 1.3))
    if error:
        raise HTTPException(500, 'Provider error')
    return generate(date, os.environ['CARRIER'], int(os.environ.get('COUNT', 500)))
