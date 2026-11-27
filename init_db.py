import os
from datetime import timedelta
from sqlalchemy import create_engine, text
from common import START, generate
engine = create_engine(os.environ['DB_SYNC'])
with engine.begin() as conn:
    conn.execute(text('''CREATE TABLE IF NOT EXISTS flights (
        carrier text NOT NULL, number text NOT NULL, origin text NOT NULL, destination text NOT NULL,
        departure timestamp NOT NULL, arrival timestamp NOT NULL, price integer NOT NULL,
        PRIMARY KEY (carrier, number, departure))'''))
    conn.execute(text('CREATE INDEX IF NOT EXISTS flights_departure_idx ON flights (departure)'))
    conn.execute(text('TRUNCATE flights'))
    for i in range(120):
        conn.execute(text('''INSERT INTO flights VALUES (:carrier,:number,:origin,:destination,
            CAST(:departure AS timestamp),CAST(:arrival AS timestamp),:price)'''), generate(START+timedelta(days=i), 'LOCAL', 1500))
    print('Loaded', conn.execute(text('SELECT count(*) FROM flights')).scalar_one(), 'flights')
engine.dispose()
