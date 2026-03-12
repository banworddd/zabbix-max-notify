# -*- coding: utf-8 -*-
"""
Пакет для отправки оповещений Zabbix в мессенджер Макс.

Модули:
    config    — загрузка конфигурации (токен, URL Zabbix, период графиков и т.д.).
    models    — модели данных: EventData и константы (критичность, emoji).
    parser    — разбор сырого сообщения от Zabbix (key=value или legacy-текст).
    formatter — сборка текста оповещения (русский язык, markdown/plain).
    graphs    — получение PNG-графиков из веб-интерфейса Zabbix.
    sender    — отправка сообщения и опционально графика в Макс через Bot API.
"""

from zabbix_max_alert.models import EventData
from zabbix_max_alert.config import ConfigLoader
from zabbix_max_alert.parser import ZabbixMessageParser
from zabbix_max_alert.formatter import AlertMessageFormatter
from zabbix_max_alert.graphs import ZabbixGraphFetcher
from zabbix_max_alert.sender import MaxAlertSender

__all__ = [
    "EventData",
    "ConfigLoader",
    "ZabbixMessageParser",
    "AlertMessageFormatter",
    "ZabbixGraphFetcher",
    "MaxAlertSender",
]
