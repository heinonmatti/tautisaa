"""Small made-up answers for the tests."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))

PLACES = [
    {"id": "fi", "fi": "Koko Suomi", "en": "Finland", "thl": "Kaikki hyvinvointialueet"},
    {"id": "pohjanmaa", "fi": "Pohjanmaa", "en": "Ostrobothnia", "thl": "Pohjanmaan hyvinvointialue", "plant_city": "Vaasa"},
    {"id": "etelapohjanmaa", "fi": "Etelä-Pohjanmaa", "en": "South Ostrobothnia", "thl": "Etelä-Pohjanmaan hyvinvointialue"},
    {"id": "helsinki", "fi": "Helsinki", "en": "Helsinki", "thl": "Helsingin kaupunki", "plant_city": "Helsinki"},
    {"id": "ahvenanmaa", "fi": "Ahvenanmaa", "en": "Åland", "thl": "Ahvenanmaa"},
]


def jsonstat(dimensions, cells):
    """An answer in THL's shape.

    `dimensions` is a list of (id, [(code, label), ...]) and `cells` a
    dictionary from a tuple of codes to the text of the cell.
    """
    codes = [[code for code, _ in members] for _, members in dimensions]
    value = {}
    for key, cell in cells.items():
        position = 0
        for listed, code in zip(codes, key):
            position = position * len(listed) + listed.index(code)
        value[str(position)] = cell
    dimension = {"id": [d for d, _ in dimensions], "size": [len(m) for _, m in dimensions]}
    for name, members in dimensions:
        dimension[name] = {
            "category": {
                "index": {code: i for i, (code, _) in enumerate(members)},
                "label": dict(members),
            }
        }
    return {"dataset": {"version": "2.0", "dimension": dimension, "value": value}}
