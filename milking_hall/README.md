# Мониторинг и оптимизация работы доильного зала

Сценарий № 6. Артемий Тихонов и Артём Хацкевич.

Санкт-Петербург, декабрь 2026 года.

Хотим закончить дойку всех 500 коров как можно раньше. Сравниваем два способа составить 100 пятёрок. В обоих случаях начинаем в 08:00 и останавливаем часы после выхода последней группы.

## Как запустить

Программа запускается с готовым списком `cows.csv` из архива. Исходная книга Excel понадобится только для повторной подготовки данных.

Распакуйте архив. Откройте терминал в папке `milking_hall`, где лежит `app.py`. Подойдёт Python 3.12–3.14. Проверяли на Python 3.14.7. Для первой установки библиотек потребуется интернет.

На Mac, если в папке уже есть настроенное окружение `.venv`, достаточно одной команды.

```bash
.venv/bin/python -m streamlit run app.py --server.address=127.0.0.1
```

При первом запуске после распаковки на Mac или Linux выполните команды по очереди.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address=127.0.0.1
```

На Windows в PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```
