"""Small additional visual index independent of the persistent FAISS volume."""
from functools import lru_cache
from pathlib import Path

import json
import cv2 as cv
import numpy as np


@lru_cache(maxsize=1)
def entries():
    names = ["Monkey.D.Luffy","Usopp","Sanji","Tony Tony.Chopper","Nami",
             "Portgas.D.Ace","Monkey.D.Luffy","Roronoa Zoro","Igaram","Koza",
             "Smoker","Chaka & Pell","Nefeltari Vivi & Karoo","Eyelashes",
             "You're the One Who's a Minnow!!!","You Still Don't Get It!!","I'm Gonna Defeat You!!!",
             "Mr.Prince"]
    costs = [None,2,2,4,1,8,7,2,1,2,6,5,3,1,1,1,6,1]
    result = {}
    for i,(name,cost) in enumerate(zip(names,costs,strict=True),1):
        key = f"ST37-{i:03}" if i<=17 else "P-162"
        kind = "Leader" if i==1 else "Event" if 15<=i<=17 else "Character"
        color = "Red Blue" if i==1 else "Blue" if 9<=i<=14 or i==18 else "Red"
        result[key] = dict(id=key,key=key,name=name,kind=kind,color=color,
                           cost=str(cost) if cost else None,
                           url=f"https://en.onepiece-cardgame.com/images/cardlist/card/{key}.png")
    result.update(json.loads(Path(__file__).with_name("st38.json").read_text()))
    return result


def descriptor(image):
    # Skip cost, power and upper badges. Retain the lower art and frame.
    tile = cv.resize(image,(210,294))
    return cv.resize(tile[12:274,10:198],(12,16),interpolation=cv.INTER_AREA)[3:]


@lru_cache(maxsize=1)
def index():
    keys,refs = [],[]
    for name in ("supplemental.npz","st38.npz"):
        with np.load(Path(__file__).with_name(name)) as data:
            keys.extend(data["keys"])
            refs.extend(data["descriptors"])
    return np.array(keys),np.int16(refs)


def identify(tile):
    keys,refs = index()
    distances = np.mean(np.abs(refs-descriptor(tile)),axis=(1,2,3))
    first,second = np.argsort(distances)[:2]
    if distances[first] <= 16 and distances[second]-distances[first] >= 12:
        return str(keys[first])
    return None
