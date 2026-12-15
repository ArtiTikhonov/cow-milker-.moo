import csv
from fractions import Fraction
from math import ceil

import pandas as pd

PREP = 2


def read_cows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, [])
        if not header or len(header) != len(set(header)):
            raise ValueError("Проверьте заголовок и названия столбцов.")
        rows = [r if len(r) == len(header) else [None] * len(header) for r in reader]
    return clean(pd.DataFrame(rows, columns=header))


def clean(table):
    cols = ["cow", "section", "daily", "flow", "last", "planned", "error"]
    if not set(cols + ["group"]).issubset(table):
        raise ValueError("Нужны столбцы " + ", ".join(cols + ["group"]))
    d = table[cols].apply(pd.to_numeric, errors="coerce")
    d["group"] = table["group"]
    whole = ["cow", "section", "last", "planned"]
    valid = (d.cow.between(1, 999999) & d.section.between(1, 10)
             & d.daily.between(1, 100) & d.flow.between(0.1, 10)
             & d["last"].between(-1440, -1) & d.planned.between(0, 480)
             & (d.planned - d["last"]).between(1, 1440)
             & d["group"].isin(["Д0", "Д1", "Д2", "Д3"])
             & d.error.between(-5, 5) & (d[whole] % 1 == 0).all(axis=1))
    good = d[valid].drop_duplicates("cow").copy()
    good[whole] = good[whole].astype(int)
    good["flow"] = good["flow"].astype(float)
    return good, [i + 2 for i in d.index if i not in good.index]


def make_groups(cows, greedy=True):
    order = cows.to_dict("records")
    for c in order:
        gap = c["planned"] - c["last"]
        milk = Fraction(str(c["daily"])) * gap / 1440
        c["expected"] = float(milk)
        c["estimate"] = float(milk / Fraction(str(c["flow"])))
    if greedy:
        order.sort(key=lambda c: c["estimate"], reverse=True)
    return [order[i:i + 5] for i in range(0, len(order), 5)]


def schedule(cows, greedy=True, prep=PREP):
    free = [0, 0]
    operator = 0
    plan = []
    for turn, group in enumerate(make_groups(cows, greedy), 1):
        lane = free.index(min(free))
        call = max(free[lane], operator)
        start = call + prep
        operator = start
        for c in group:
            liters = c["expected"] * (1 + c["error"] / 100)
            duration = ceil(round(liters / c["flow"], 10))
            c.update(turn=turn, lane=lane + 1, call=call, start=start,
                     end=start + duration, liters=liters)
        free[lane] = max(c["end"] for c in group)
        for c in group:
            c["release"] = free[lane]
        plan.extend(group)
    return pd.DataFrame(plan)


def snapshot(plan, now):
    p = plan.copy()
    p["collected"] = ((now - p.start).clip(lower=0) * p.flow).clip(upper=p.liters)
    p["status"] = "В секции"
    p.loc[p.call <= now, "status"] = "Подготовка"
    p.loc[p.start <= now, "status"] = "Доится"
    p.loc[p.end <= now, "status"] = "Ждёт выхода"
    p.loc[p.release <= now, "status"] = "Завершено"
    p["forecast"] = p.start + p.estimate.round(10).map(ceil)
    return p


def metrics(plan):
    finish = int(plan.release.max())
    return {"Длительность, мин": finish,
            "Подоено коров": len(plan),
            "Молоко за смену, л": plan.liters.sum(),
            "Коров в час": len(plan) * 60 / finish,
            "Ожидание общего выхода, место-мин": (plan.release - plan.end).sum()}


def curves(plan, finish):
    milk, done = [0.] * (finish + 1), [0] * (finish + 1)
    for c in plan.itertuples():
        if c.end <= finish:
            done[c.end] += 1
        left = c.liters
        for t in range(c.start + 1, min(c.end, finish) + 1):
            milk[t] += min(left, c.flow)
            left -= c.flow
    return pd.DataFrame({"milk": milk, "done": done}).cumsum()


def savings(minutes):
    launch = 10_000 + 40 * 400 + 2 * 5_000
    support = 500 * 12
    wages = minutes / 60 * 700 * 360
    yearly = wages - support
    payback = launch / yearly * 12 if yearly > 0 else None
    first_year = yearly - launch
    return wages, yearly, payback, first_year, 100 * first_year / launch
