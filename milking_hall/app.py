from datetime import datetime
from pathlib import Path
from sqlite3 import Error as DatabaseError
from time import sleep

import pandas as pd
import streamlit as st
from algorithm import PREP, curves, metrics, read_cows, schedule, snapshot
from database import history

st.set_page_config(page_title="Доильный зал", layout="wide")
s = st.session_state


def clock(t):
    day, minute = divmod(480 + int(t), 1440)
    prefix = "вчера " if day < 0 else (f"+{day} сут. " if day > 0 else "")
    return f"{prefix}{minute // 60:02}:{minute % 60:02}"


def fmt(number, digits=2):
    return f"{number:,.{digits}f}".replace(",", " ").replace(".", ",")


def reset():
    s.now, s.playing = 0, False
    s.run = datetime.now().isoformat(timespec="microseconds")


def jump(minute):
    if minute == 0:
        reset()
    else:
        s.now, s.playing = minute, False


@st.cache_data(show_spinner=False)
def calculate(cows):
    ordinary = schedule(cows, False)
    smart = schedule(cows, True)
    return ordinary, smart


def compare(a, b):
    end_a, end_b = int(a.release.max()), int(b.release.max())
    delta = end_a - end_b
    st.subheader(f"По списку до {clock(end_a)}, с подбором до {clock(end_b)}")
    if delta:
        change = "сократилось" if delta > 0 else "увеличилось"
        st.write(f"С подбором время дойки {change} на **{abs(delta)} мин "
                 f"({fmt(100 * abs(delta) / end_a)}%)**.")
    else:
        st.write("Оба способа заняли одинаковое время.")
    if len(a) == 500:
        target = "достигнута" if delta / end_a >= 0.1 else "не достигнута"
        st.caption(f"Цель проекта {target}. По ТЗ нужно сократить время дойки минимум на 10%.")
    data = pd.DataFrame({"По списку": metrics(a), "Жадный подбор": metrics(b)})
    for name in data:
        data[name] = [fmt(x, 2 if label in ("Молоко за смену, л", "Коров в час") else 0)
                      for label, x in data[name].items()]
    data.index.name = "Показатель за всю дойку"
    st.table(data)
    st.caption("Если четыре коровы закончили доиться и ждут пятую по 3 минуты, "
               "в сумме это 12 место-минут. Объём молока каждой коровы одинаков в обоих опытах.")
    finish = max(end_a, end_b)
    first, second = curves(a, finish), curves(b, finish)
    for col, field, title in zip(st.columns(2), ["done", "milk"], ["Подоено коров", "Собрано, л"]):
        col.write(f"**{title}**")
        chart = pd.DataFrame({"По списку": first[field], "Подбор": second[field]})
        col.line_chart(chart, x_label="Минуты с 08:00", height=215)


try:
    cows, errors = read_cows(Path(__file__).with_name("cows.csv"))
except (OSError, ValueError) as error:
    st.error(f"Проверьте cows.csv. {error}")
    st.stop()
if errors:
    st.warning("Пропускаем строки с ошибками и повторы. Номера строк в CSV — " + ", ".join(map(str, errors)))
if cows.empty:
    st.error("Нет корректных записей.")
    st.stop()
if len(cows) != 500:
    st.warning(f"В расчёте {len(cows)} коров из 500. Проверьте файл перед сравнением с отчётом.")

with st.sidebar:
    st.header("Настройки")
    mode = st.radio("Как составить пятёрки", ["Жадный подбор", "По списку"], on_change=reset)
    st.caption("Подбор объединяет коров с близким временем доения. По списку берём по пять строк из файла подряд.")
    with st.expander("Изменить скорость"):
        number = st.selectbox("Номер для опыта", cows.cow.tolist())
        mask = cows.cow == number
        original = float(cows.loc[mask, "flow"].iloc[0])
        speed = st.number_input("Скорость, л/мин", 0.1, 10., original, 0.1, key=f"v{number}", format="%.1f")
        cows.loc[mask, "flow"] = speed
        if speed != original:
            st.button("Вернуть исходную скорость", on_click=s.update, args=({f"v{number}": original},))
        st.caption(f"Исходная скорость № {number} — {original:g} л/мин. Изменение действует "
                   "для одной коровы в обоих режимах. Файл остаётся прежним.")
    with st.expander("Данные из Excel"):
        st.write("ЖК «Бобров», июль 2025 года. Из 3 043 фуражных коров 2 711 дойных.")
        st.caption("Средний удой на дойную корову по Excel равен 35,65 × 3 043 ÷ 2 711 ≈ 40,016 л/сутки.")
        st.write(f"В модели {len(cows)} коров. Средний суточный удой — {fmt(cows.daily.mean(), 3)} л.")
        counts = cows["group"].value_counts()
        st.write("   ".join(f"Д{i} — {counts.get('Д' + str(i), 0)}" for i in range(4)))
        st.caption("Из сводки взяты средний удой и доли групп. Номера, индивидуальные удои, "
                   "скорости и время доений смоделированы. Подготовка данных — make_data.py.")
    if "run" not in s or not cows.equals(s.get("data")):
        reset()
        s.data = cows
    ordinary, smart = calculate(cows)
    plan = smart if mode == "Жадный подбор" else ordinary
    finish = int(plan.release.max())
    for minute in [0, 7, 13, 360]:
        label = "Сначала" if minute == 0 else "К " + clock(minute)
        st.button(label, on_click=jump, args=(minute,), disabled=finish < minute, width="stretch")
    st.caption("Модель одной дойки. Шаг — одна минута. Работаем до выхода последней пятёрки.")
    if speed != original:
        st.warning(f"В обоих расчётах изменена скорость № {number}.")

now = s.now
rows = snapshot(plan, now)
done = rows[rows.end <= now]
waiting = rows[rows.call > now]

st.header(f"Доильный зал, {clock(now)}")
buttons = st.columns(4)
if buttons[0].button("Пауза" if s.playing else "Старт", disabled=now >= finish, width="stretch"):
    s.playing = not s.playing
    st.rerun()
for col, label, step in zip(buttons[1:], ["+1 мин", "+10 мин", "К итогу"], [1, 10, finish]):
    if col.button(label, disabled=now >= finish, width="stretch"):
        s.now, s.playing = min(finish, now + step), False
        st.rerun()

hall, comparison = st.tabs(["Зал", "Сравнение"])
with hall:
    a, b, c, d = st.columns(4)
    a.metric("Собрано, л", fmt(rows.collected.sum()))
    b.metric("Закончили доение", f"{len(done)} из {len(rows)}")
    c.metric("Доятся", int((rows.status == "Доится").sum()))
    d.metric("Остались в секциях", len(waiting))
    if now == finish:
        st.success(f"Все {len(plan)} коров вышли из зала. Дойка заняла {finish} мин. "
                   f"Пропускная способность — {fmt(len(plan) * 60 / finish)} гол./ч.")
    if now == 360 and now < finish:
        st.info("С начала прошло шесть часов. Продолжаем дойку до выхода последней группы.")
    slow = rows[(rows.status == "Доится") & (now >= rows.forecast)]
    if not slow.empty:
        st.error("Задержка доения у № " + ", ".join(map(str, slow.cow)) + ". Проверьте показания.")

    operator, exits = now, []
    for lane, column in enumerate(st.columns(2), 1):
        row = rows[(rows.lane == lane) & (rows.call <= now) & (now < rows.release)].copy()
        if row.empty:
            column.write(f"**Установка {lane} свободна**")
            exits.append(now)
            continue
        operator = max(operator, row.start.iloc[0])
        row["left"] = (row.forecast - now).clip(lower=1).where(row.end > now, 0)
        exits.append(now + row.left.max())
        column.write(f"**Установка {lane}**. Прогноз выхода в {clock(exits[-1])}")
        column.caption(f"Пятёрка № {row.turn.iloc[0]}. Начало доения в {clock(row.start.iloc[0])}.")
        column.dataframe(pd.DataFrame({"№": row.cow, "Состояние": row.status,
                         "Собрано, л": row.collected.map(fmt), "Осталось, мин": row.left}),
                         hide_index=True, width="stretch")
    if not waiting.empty:
        group = waiting[waiting.turn == waiting.turn.iloc[0]]
        ids = ", ".join(map(str, group.cow))
        call = max(operator, min(exits))
        st.info(f"Следующая пятёрка № {group.turn.iloc[0]} — коровы № {ids}. "
                f"Ориентировочное начало подготовки в {clock(call)}.")
        st.caption(f"Один оператор готовит пятёрку за {PREP} мин. Коровы выходят из установки вместе. "
                   "При задержке прогноз сдвигается на минуту до следующей проверки.")
    with st.expander("План пятёрок на смену"):
        st.caption("Работник подводит группы по порядку. Установку выбираем по мере освобождения.")
        view = rows[["turn", "cow", "section", "group", "estimate", "status"]].copy()
        view["estimate"] = view.estimate.map(fmt)
        view.columns = ["Пятёрка", "№ коровы", "Секция", "Физ. группа", "Прогноз доения, мин", "Состояние"]
        st.dataframe(view, hide_index=True, width="stretch")
        export = view.drop(columns="Состояние").to_csv(index=False, sep=";")
        st.download_button("Скачать план", export.encode("utf-8-sig"), "plan.csv", mime="text/csv")
    with st.expander("Карточка коровы и история доений"):
        number = st.selectbox("Номер коровы", sorted(rows.cow))
        cow = rows[rows.cow == number].iloc[0]
        st.write(f"№ {number}. Секция № {cow.section}. Группа {cow.group}. Пятёрка № {cow.turn}. {cow.status}. "
                 f"Прошлое доение в {clock(cow['last'])}. По исходному плану — {clock(cow.planned)}. "
                 f"Удой {fmt(cow.daily)} л/сутки, скорость {cow.flow:g} л/мин. "
                 f"Прогноз — {fmt(cow.expected)} л за {fmt(cow.estimate)} мин. Собрано {fmt(cow.collected)} л.")
        try:
            records = history(s.run, mode, done, number, now)
        except (DatabaseError, OSError):
            st.error("Не удалось открыть журнал. Проверьте права на запись в папке проекта.")
            st.stop()
        for field in ["start", "end"]:
            records[field] = records[field].map(clock)
        records["liters"] = records["liters"].map(fmt)
        records.columns = ["Запуск", "Режим", "Установка", "Пятёрка", "Начало", "Конец", "Литры"]
        st.dataframe(records, hide_index=True)
    st.write("**Сколько молока собрано с начала работы**")
    st.line_chart(curves(plan, now).milk.rename("Молоко, л"), x_label="Минуты с 08:00", height=180)
with comparison:
    compare(ordinary, smart)

if s.now >= finish:
    s.playing = False
if s.playing:
    sleep(1)
    s.now += 1
    st.rerun()
