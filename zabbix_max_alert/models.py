# -*- coding: utf-8 -*-
"""
Модели данных для оповещений Zabbix → Макс.

Содержит структуру события (EventData) и константы для отображения
критичности (русские названия, emoji).
"""

from dataclasses import dataclass
from typing import Dict


@dataclass
class EventData:
    """
    Данные события Zabbix, извлечённые из тела сообщения (message).

    Заполняется парсером из формата key=value или из legacy-текста
    шаблона Zabbix. Используется форматтером для сборки текста и
    загрузчиком графиков для запроса chart по itemid.

    Attributes:
        time: Время события (строка, как в сообщении).
        date: Дата события (строка).
        name: Название триггера / события.
        host: Имя узла сети (хост).
        severity: Уровень критичности (not classified, warning, disaster и т.д.).
        opdata: Операционные данные (operational data) из триггера.
        eventid: Идентификатор события в Zabbix.
        triggerurl: URL из настроек триггера (опционально).
        itemid: Идентификатор(ы) элемента данных для графика (пробел-разделённые).
        triggerid: Идентификатор триггера.
    """

    time: str = ""
    date: str = ""
    name: str = ""
    host: str = ""
    severity: str = ""
    opdata: str = ""
    eventid: str = ""
    triggerurl: str = ""
    itemid: str = ""
    triggerid: str = ""


# Русские названия уровней критичности Zabbix (для отображения в сообщении).
SEVERITY_RU: Dict[str, str] = {
    "not classified": "Не классифицировано",
    "information": "Информация",
    "warning": "Предупреждение",
    "average": "Средняя",
    "high": "Высокая",
    "disaster": "Катастрофа",
}

# Emoji по уровню критичности (для plain/markdown без учёта subject).
SEVERITY_EMOJI: Dict[str, str] = {
    "not classified": "⁉️",
    "information": "💙",
    "warning": "💛",
    "average": "🧡",
    "high": "❤️",
    "disaster": "💔",
}
