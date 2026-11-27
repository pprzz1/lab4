import random
from datetime import date, datetime, timedelta
from collections import defaultdict
from bisect import bisect_left, bisect_right

AIRPORTS = 'SVO DME VKO LED OVB SVX KZN AER UFA KRR ROV KUF PEE CEK OMS TJM TOF KJA IKT UUD HTA VVO KHV YKS MRV MCX ARH MMK KGD DYR'.split()
START = date(2026, 11, 1)

def generate(day, carrier, count):
    rng = random.Random(f'{day}-{carrier}')
    midnight = datetime.combine(day, datetime.min.time())
    flights = []
    for i in range(count):
        origin, destination = rng.sample(AIRPORTS, 2)
        departure = midnight + timedelta(minutes=rng.randrange(1440))
        arrival = departure + timedelta(minutes=rng.randint(60, 360))
        flights.append(dict(carrier=carrier, number=f'{carrier}{i+1:04}', origin=origin,
            destination=destination, departure=departure.isoformat(), arrival=arrival.isoformat(),
            price=rng.randint(2000, 25000)))
    return flights

def routes(flights, origin, destination):
    outgoing = defaultdict(list)
    for f in flights:
        outgoing[f['origin']].append((datetime.fromisoformat(f['departure']), datetime.fromisoformat(f['arrival']), f))
    for group in outgoing.values():
        group.sort(key=lambda item: item[0])
    departures = {a: [item[0] for item in group] for a, group in outgoing.items()}
    found = []
    def walk(airport, visited, legs, arrival, price):
        if airport == destination:
            found.append(dict(price=price, flights=legs))
            return
        if len(legs) == 3:
            return
        group = outgoing[airport]
        if arrival is not None and group:
            times = departures[airport]
            group = group[bisect_left(times, arrival+timedelta(hours=1)):bisect_right(times, arrival+timedelta(hours=6))]
        for dep, arr, f in group:
            if f['destination'] in visited:
                continue
            walk(f['destination'], visited | {f['destination']}, legs+[f], arr, price+f['price'])
    walk(origin, {origin}, [], None, 0)
    return sorted(found, key=lambda x: (x['price'], tuple((f['carrier'], f['number']) for f in x['flights'])))[:20]
