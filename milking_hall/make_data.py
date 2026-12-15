import csv
import random
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


def find_farm(sheet):
    matches = []
    for number, row in enumerate(sheet.iter_rows(min_row=4, values_only=True), 4):
        if len(row) >= 5 and row[0] == datetime(2025, 7, 1) and row[4] == "ЖК Бобров":
            matches.append(row)
            print(sheet.title, "— строка", number)
    if len(matches) != 1:
        raise ValueError(f"На листе {sheet.title} нужна одна запись за июль 2025 года.")
    return matches[0]


def read_farm(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        herd = find_farm(book["Herd maintenance"])
        dairy = find_farm(book["Dairy indicators"])
    finally:
        book.close()

    if len(herd) < 12 or len(dairy) < 11:
        raise ValueError("В книге не хватает столбцов с данными о стаде.")
    total, milking, dry = herd[7:10]
    counts = dairy[7:11]
    if any(not isinstance(x, (int, float)) or x < 0 or x % 1 for x in herd[7:10] + dairy[5:11]):
        raise ValueError("Численность стада и групп должна быть целым неотрицательным числом.")
    if not milking or not isinstance(herd[11], (int, float)) or herd[11] <= 0:
        raise ValueError("Проверьте число дойных коров и удой на фуражную корову.")
    if (total, milking) != dairy[5:7] or total != milking + dry or sum(counts) != milking:
        raise ValueError("Поголовье на двух листах не сходится.")
    average = herd[11] * total / milking
    sizes = [round(500 * count / milking) for count in counts]
    if sum(sizes) != 500:
        raise ValueError("Проверьте округление численности групп.")
    return average, sizes


def generate(average, sizes):
    rng = random.Random(6)
    rows = []
    time = 0
    sections = [(47, 45)] * 3 + [(40, 42)] * 4 + [(33, 39)] * 3
    for section, (base, step) in enumerate(sections, 1):
        for j in range(50):
            weight = rng.randint(base - 3, base + 3)
            flow = round(min(3.9, max(1.7, rng.gauss(2.75, 0.5))), 1)
            gap = rng.randint(460, 500)
            planned = time + (15 if j >= 25 else 0)
            rows.append([101 + len(rows), section, weight, flow,
                         planned - gap, planned, rng.randint(-5, 5)])
        time += step

    mean_weight = mean(row[2] for row in rows)
    groups = [f"Д{i}" for i, size in enumerate(sizes) for _ in range(size)]
    rng.shuffle(groups)
    for row, group in zip(rows, groups):
        row[2] = average * row[2] / mean_weight
        row.append(group)
    return rows


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Укажите путь к таблице, например python3 make_data.py "milk.xlsx"')
    try:
        average, sizes = read_farm(sys.argv[1])
    except (OSError, KeyError, ValueError, BadZipFile, InvalidFileException) as error:
        sys.exit(f"Проверьте исходную книгу. {error} Файл cows.csv не изменён.")
    rows = generate(average, sizes)
    output = Path(__file__).with_name("cows.csv")
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["cow", "section", "daily", "flow", "last", "planned", "error", "group"])
        writer.writerows(rows)
    print("Средний удой, л/сутки", f"{average:.3f}".replace(".", ","))
    print("Д0, Д1, Д2, Д3", sizes)
    print("Сохранено", len(rows), "записей в", output.name)
