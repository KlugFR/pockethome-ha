#!/usr/bin/env python3
"""Relevé en LECTURE SEULE (cache de la centrale, pas de radio) : une ligne par minute et par pièce.
Usage : caffeinate -i python3 -I scripts/log_output.py 192.168.253.165 10:00 > screens/sortie.csv
(`caffeinate -i` empêche la veille du Mac ; le script s'arrête à l'heure donnée.)"""
import asyncio, importlib.util, os, sys, time
from datetime import datetime, timedelta

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components", "pockethome", "protocol.py")
spec = importlib.util.spec_from_file_location("protocol", path)
m = importlib.util.module_from_spec(spec)
sys.modules["protocol"] = m
spec.loader.exec_module(m)


async def main(host, until):
    client = m.PocketHomeClient(host, 4000)
    print("heure,piece,consigne,temperature,sortie_active,hors_reseau", flush=True)
    h, mi = map(int, until.split(":"))
    end = datetime.now().replace(hour=h, minute=mi, second=0, microsecond=0)
    if end <= datetime.now():
        end += timedelta(days=1)  # lancé le soir : s'arrête le lendemain matin
    while datetime.now() < end:
        try:
            for r in await client.rooms():
                print(f"{datetime.now():%H:%M:%S},{r.name},{r.setpoint},{r.temperature},{int(r.output_on)},{int(r.unreachable)}", flush=True)
        except Exception as err:  # la centrale est capricieuse : on continue
            print(f"{datetime.now():%H:%M:%S},ERREUR,{err}", flush=True)
        await asyncio.sleep(60)


asyncio.run(main(sys.argv[1], sys.argv[2]))
