#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт оповещения Zabbix → Макс (точка входа для Zabbix Alert Script).

Zabbix вызывает: max_zabbix_alert.py <sendto> <subject> <message>.
Конфигурация: переменные окружения (ZABBIX_*, ENABLE_GRAPH и т.д.) и при необходимости
дефолты ниже. Вся логика вынесена в пакет zabbix_max_alert.
"""

if __name__ == "__main__":
    from zabbix_max_alert.run import main
    main(
        default_bot_token=None,
        default_target_chat_id=None,
        default_text_mode="max_markdown",
    )
