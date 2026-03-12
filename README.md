# Zabbix → MAX notifier

Скрипт для отправки оповещений из Zabbix в мессенджер **MAX**. Поддерживает:

- отправку текста (markdown/plain)
- опциональное получение **PNG-графика** из веб-интерфейса Zabbix по `itemid`

## Как это работает 

1. Zabbix вызывает `max_zabbix_alert.py` как *Alert script* и передаёт 3 аргумента: `<sendto> <subject> <message>`.
2. Скрипт читает настройки из `.env` (через `python-dotenv`) и из окружения.
3. `message` парсится в структуру события (`EventData`) из формата **key=value** (рекомендуется) или legacy-текста.
4. Собирается итоговый текст на русском + emoji по критичности.
5. Текст отправляется в MAX.
6. Если включено `ENABLE_GRAPH=true` и в сообщении есть `itemid` — выполняется логин в Zabbix Web UI и скачивается PNG графика (`chart.php`, fallback `chart3.php`), затем картинка отправляется отдельным сообщением.

## Установка

Требования: Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Настройка `.env`

1. Скопируйте пример:

```bash
cp .env.example .env
```

2. Заполните как минимум:

- `BOT_TOKEN`
- `TARGET_CHAT_ID`

Если нужны графики — также заполните `ZABBIX_URL`, `ZABBIX_USER`, `ZABBIX_PASSWORD` и включите `ENABLE_GRAPH=true`.

Файл `.env` добавлен в `.gitignore` и **не должен попадать в репозиторий**.

### Логи 

Скрипт пишет лог в файл с ротацией (по умолчанию `./zabbix-max-bot.log` в корне проекта).

- Чтобы включить максимально подробную диагностику получения графиков, поставьте:
  - `LOG_LEVEL=DEBUG`
- Путь можно изменить:
  - `LOG_FILE=/var/log/zabbix/zabbix-max-bot.log`

## Настройка в Zabbix

### 1) Размещение скрипта

Скопируйте проект на сервер Zabbix в каталог alertscripts (например, `/usr/lib/zabbix/alertscripts/`) целиком:

```bash
cp -r zabbix-max-bot /usr/lib/zabbix/alertscripts/
chmod +x /usr/lib/zabbix/alertscripts/zabbix-max-bot/max_zabbix_alert.py
```

### 2) Media type (Script)

Создайте Media type типа **Script** и укажите:

- **Script name**: `max_zabbix_alert.py`
- **Script parameters** (3 строки):
  - `{ALERT.SENDTO}`
  - `{ALERT.SUBJECT}`
  - `{ALERT.MESSAGE}`

Это стандартные параметры для alert scripts в Zabbix (см. документацию: `https://www.zabbix.com/documentation/6.0/en/manual/config/notifications/media/script`).

### 3) User / Media

Добавьте пользователю Media c созданным Media type.

- Поле **Send to** может быть любым (скрипт сейчас отправляет в фиксированный `TARGET_CHAT_ID` из `.env`), но Zabbix всё равно требует значение.

### 4) Action / Operations / Message template

В Action задайте текст сообщения так, чтобы `message` был в формате **key=value** (каждое поле с новой строки).

Пример шаблона **Message**:

```text
time={EVENT.TIME}
date={EVENT.DATE}
name={EVENT.NAME}
host={HOST.NAME}
severity={TRIGGER.SEVERITY}
opdata={EVENT.OPDATA}
eventid={EVENT.ID}
triggerurl={TRIGGER.URL}
itemid={ITEM.ID}
triggerid={TRIGGER.ID}
```

Примечания:

- Для графиков важен `itemid`: скрипт берёт **первый числовой** `itemid` из строки.
- Если `TRIGGER.URL` пуст — ссылка не добавляется.

## Получение графиков

Для отправки изображения графика должны выполняться следующие условия:

- В `.env` задано `ENABLE_GRAPH=true`.
- В тексте `message` передаётся `itemid=...` (см. шаблон выше).
- В `.env` заданы корректные `ZABBIX_URL`, `ZABBIX_USER`, `ZABBIX_PASSWORD`.
- Учётная запись Zabbix, указанная в `.env`, имеет доступ к соответствующим элементам данных и узлам сети.

Технически график скачивается через web endpoints:

- `chart.php?itemids[0]=...&from=now-{period}&to=now` (основной)
- `chart3.php?...&items[0][itemid]=...` (fallback)

Скрипт проверяет, что ответ реально PNG (по сигнатуре файла), чтобы не отправить HTML-страницу логина.

## Локальный запуск для проверки

```bash
python3 max_zabbix_alert.py dummy "Problem: Test" $'name=CPU high\nhost=srv01\nseverity=high\nitemid=12345'
```

## Структура кода

| Модуль | Назначение | Основные классы/функции |
|--------|------------|-------------------------|
| `max_zabbix_alert.py` | Тонкая точка входа для Zabbix (*Alert script*). Принимает `<sendto> <subject> <message>` и делегирует работу в пакет `zabbix_max_alert`. | `if __name__ == "__main__": main(...)` |
| `zabbix_max_alert/config.py` | Загрузка и валидация конфигурации из окружения/.env: токен бота, chat_id, настройки Zabbix, включение графиков и т.п. | `ConfigLoader` |
| `zabbix_max_alert/models.py` | Структуры данных для события и константы: русские названия критичности, emoji. | `EventData`, `SEVERITY_RU`, `SEVERITY_EMOJI` |
| `zabbix_max_alert/parser.py` | Разбор `message` от Zabbix в `EventData`: сначала `key=value`, затем fallback по регуляркам под стандартный текстовый шаблон (включая `itemid:`). | `ZabbixMessageParser` |
| `zabbix_max_alert/formatter.py` | Формирование читаемого текста на русском для отправки в MAX с учётом критичности, даты/времени, operational data и ссылки. | `AlertMessageFormatter` |
| `zabbix_max_alert/graphs.py` | Логин в веб-интерфейс Zabbix и получение PNG-графика по `itemid` через `chart.php` (и `chart3.php` как fallback), с проверкой, что это реально PNG. | `ZabbixGraphFetcher` |
| `zabbix_max_alert/sender.py` | Склеивает всё: парсер → форматтер → загрузчик графика → отправка текста и (при наличии) графика в MAX. | `MaxAlertSender` |
| `zabbix_max_alert/run.py` | CLI-обвязка: грузит `.env`, настраивает логирование и конфиг, создаёт `MaxAlertSender` и запускает отправку. | `main()` |
| `zabbix_max_alert/logging_setup.py` | Централизованная настройка логирования в файл с ротацией и безопасным fallback на stderr. | `setup_logging()` |

## Права и владельцы файлов

Рекомендуемые права в каталоге alertscripts (пример пути `/usr/lib/zabbix/alertscripts/zabbix-max-bot`):

- **Владелец и группа**: пользователь/группа Zabbix (часто `zabbix:zabbix`):

```bash
chown -R zabbix:zabbix /usr/lib/zabbix/alertscripts/zabbix-max-bot
```

- **Исполняемый бит** только у основного скрипта:

```bash
chmod 750 /usr/lib/zabbix/alertscripts/zabbix-max-bot/max_zabbix_alert.py
```

- Остальные файлы Python (`*.py`) можно оставить с правами `640` или `644` (чтение для zabbix, опционально для группы):

```bash
find /usr/lib/zabbix/alertscripts/zabbix-max-bot -type f -name '*.py' ! -name 'max_zabbix_alert.py' -exec chmod 640 {} \;
```

- Каталог, где будет лежать лог (если выносите его из проекта), должен быть **доступен на запись** пользователю Zabbix, например:

```bash
mkdir -p /var/log/zabbix
chown zabbix:zabbix /var/log/zabbix
chmod 750 /var/log/zabbix
```

И в `.env`:

```env
LOG_FILE=/var/log/zabbix/zabbix-max-bot.log
LOG_LEVEL=DEBUG
```

