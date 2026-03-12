# -*- coding: utf-8 -*-
"""
Разбор сырого тела сообщения от Zabbix в структурированные данные события.

Поддерживает два формата:
    1) key=value (построчно) — рекомендуемый; ключи: time, date, name, host,
       severity, opdata, eventid, triggerurl, itemid, triggerid.
    2) Legacy-текст шаблона Zabbix — «Problem name:», «Host:», «Severity:» и т.д.;
       дата/время по шаблону «Problem started at ... on ...», URL отдельной строкой.
"""

import re
from typing import Dict

from zabbix_max_alert.models import EventData


class ZabbixMessageParser:
    """
    Парсер тела сообщения (message), передаваемого Zabbix в скрипт оповещения.

    Zabbix вызывает скрипт с аргументами: <sendto> <subject> <message>.
    Данный класс разбирает <message> и заполняет EventData. Сначала применяется
    разбор в формате key=value; если ни одно поле не совпало — используется
    fallback по регулярным выражениям под legacy-шаблон Zabbix.
    """

    # Соответствие имени ключа в сообщении и атрибута EventData.
    KEY_MAP: Dict[str, str] = {
        "time": "time",
        "date": "date",
        "name": "name",
        "host": "host",
        "severity": "severity",
        "opdata": "opdata",
        "eventid": "eventid",
        "triggerurl": "triggerurl",
        "itemid": "itemid",
        "triggerid": "triggerid",
    }

    # Регулярные выражения для legacy-формата (стандартный шаблон Zabbix —
    # человекочитаемый текст, а не key=value).
    LEGACY_PATTERNS = {
        "time_date": r"Problem started at\s+(.+?)\s+on\s+(.+)",
        "name": r"Problem name:\s*(.+)",
        "host": r"Host:\s*(.+)",
        "severity": r"Severity:\s*(.+)",
        "opdata": r"Operational data:\s*(.+)",
        "eventid": r"Original problem ID:\s*(.+)",
        # Дополнительно понимаем строку вида "itemid: 12345"
        "itemid": r"itemid:\s*(.+)",
    }

    def parse(self, raw_message: str) -> EventData:
        """
        Разбирает сырое сообщение и возвращает заполненный EventData.

        Args:
            raw_message: Строка тела сообщения от Zabbix (может быть многострочной).

        Returns:
            Экземпляр EventData с заполненными полями (несовпадшие остаются пустыми).
        """
        event = EventData()
        if self._parse_key_value(raw_message, event):
            return event
        self._parse_legacy(raw_message, event)
        return event

    def _parse_key_value(self, raw_message: str, event: EventData) -> bool:
        """
        Разбор формата key=value. Возвращает True, если хотя бы одно поле распознано.
        """
        matched = False
        for line in raw_message.splitlines():
            line = line.strip()
            if not line or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip().lower()
            value = value.strip()
            if key in self.KEY_MAP:
                setattr(event, self.KEY_MAP[key], value)
                matched = True
        return matched

    def _parse_legacy(self, raw_message: str, event: EventData) -> None:
        """
        Fallback: разбор человекочитаемого текста стандартного шаблона Zabbix.
        Заполняет event по совпадениям с LEGACY_PATTERNS; URL распознаётся по началу http(s):.
        """
        lines = [ln.strip() for ln in raw_message.splitlines() if ln.strip()]
        for line in lines:
            m = re.match(self.LEGACY_PATTERNS["time_date"], line, flags=re.IGNORECASE)
            if m:
                event.time = m.group(1).strip()
                event.date = m.group(2).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["name"], line, flags=re.IGNORECASE)
            if m:
                event.name = m.group(1).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["host"], line, flags=re.IGNORECASE)
            if m:
                event.host = m.group(1).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["severity"], line, flags=re.IGNORECASE)
            if m:
                event.severity = m.group(1).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["opdata"], line, flags=re.IGNORECASE)
            if m:
                event.opdata = m.group(1).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["eventid"], line, flags=re.IGNORECASE)
            if m:
                event.eventid = m.group(1).strip()
                continue
            m = re.match(self.LEGACY_PATTERNS["itemid"], line, flags=re.IGNORECASE)
            if m:
                # Сохраняем как есть: могут быть несколько itemid через пробел.
                event.itemid = m.group(1).strip()
                continue
            if line.startswith("http://") or line.startswith("https://"):
                event.triggerurl = line
