# -*- coding: utf-8 -*-
"""
Загрузка и валидация конфигурации для Zabbix → Макс.

Читает настройки из переменных окружения и опционально из значений
по умолчанию (токен и chat_id могут быть заданы в коде при вызове).
Валидирует обязательные поля и типы (целые числа для chat_id и периода графиков).
"""

import os
import sys
from typing import Any, Dict, Optional


def _to_bool(value: Optional[str], default: bool = False) -> bool:
    """Преобразует строку в bool. Поддерживает 1/0, true/false, yes/no, on/off."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class ConfigLoader:
    """
    Загрузчик конфигурации для нотификатора Zabbix → Макс.

    Источники:
        - Обязательные для отправки: BOT_TOKEN, TARGET_CHAT_ID (могут быть
          переданы как default_* в load() или заданы в окружении).
        - Zabbix: ZABBIX_URL, ZABBIX_USER, ZABBIX_PASSWORD, ZABBIX_VERIFY_SSL,
          ZABBIX_GRAPH_PERIOD, ENABLE_GRAPH.
        - Текст: TEXT_MODE (max_markdown, html, plain).

    При отсутствии BOT_TOKEN или TARGET_CHAT_ID пишет в stderr и завершает
    процесс через sys.exit(1). Аналогично при неверном формате TARGET_CHAT_ID
    или ZABBIX_GRAPH_PERIOD.
    """

    ENV_BOT_TOKEN = "BOT_TOKEN"
    ENV_TARGET_CHAT_ID = "TARGET_CHAT_ID"
    ENV_TEXT_MODE = "TEXT_MODE"
    ENV_ZABBIX_URL = "ZABBIX_URL"
    ENV_ZABBIX_USER = "ZABBIX_USER"
    ENV_ZABBIX_PASSWORD = "ZABBIX_PASSWORD"
    ENV_ZABBIX_GRAPH_PERIOD = "ZABBIX_GRAPH_PERIOD"
    ENV_ZABBIX_VERIFY_SSL = "ZABBIX_VERIFY_SSL"
    ENV_ENABLE_GRAPH = "ENABLE_GRAPH"

    def __init__(
        self,
        default_bot_token: Optional[str] = None,
        default_target_chat_id: Optional[int] = None,
        default_text_mode: str = "max_markdown",
    ) -> None:
        """
        Args:
            default_bot_token: Токен бота по умолчанию (если не задан в env).
            default_target_chat_id: ID чата по умолчанию (если не задан в env).
            default_text_mode: Режим форматирования текста: max_markdown, html или plain.
        """
        self._default_bot_token = default_bot_token or ""
        self._default_target_chat_id = default_target_chat_id
        self._default_text_mode = (default_text_mode or "max_markdown").strip().lower()

    def load(self) -> Dict[str, Any]:
        """
        Собирает конфиг из окружения и дефолтов, валидирует и возвращает словарь.

        Returns:
            Словарь с ключами: BOT_TOKEN, TARGET_CHAT_ID, TEXT_MODE, ZABBIX_URL,
            ZABBIX_USER, ZABBIX_PASSWORD, ZABBIX_GRAPH_PERIOD, ZABBIX_VERIFY_SSL,
            ENABLE_GRAPH.

        Exits:
            sys.exit(1) при отсутствии BOT_TOKEN/TARGET_CHAT_ID или неверном формате.
        """
        zabbix_url = os.getenv(self.ENV_ZABBIX_URL, "").strip()
        if zabbix_url and not zabbix_url.endswith("/"):
            zabbix_url += "/"

        cfg: Dict[str, Any] = {
            "BOT_TOKEN": os.getenv(self.ENV_BOT_TOKEN) or self._default_bot_token,
            "TARGET_CHAT_ID": os.getenv(self.ENV_TARGET_CHAT_ID) or self._default_target_chat_id,
            "TEXT_MODE": (os.getenv(self.ENV_TEXT_MODE) or self._default_text_mode).strip().lower(),
            "ZABBIX_URL": zabbix_url,
            "ZABBIX_USER": os.getenv(self.ENV_ZABBIX_USER),
            "ZABBIX_PASSWORD": os.getenv(self.ENV_ZABBIX_PASSWORD),
            "ZABBIX_GRAPH_PERIOD": os.getenv(self.ENV_ZABBIX_GRAPH_PERIOD, "10800"),
            "ZABBIX_VERIFY_SSL": _to_bool(os.getenv(self.ENV_ZABBIX_VERIFY_SSL), default=True),
            "ENABLE_GRAPH": _to_bool(os.getenv(self.ENV_ENABLE_GRAPH), default=False),
        }

        if not cfg["BOT_TOKEN"]:
            sys.stderr.write("BOT_TOKEN не задан в коде и в окружении\n")
            sys.exit(1)

        raw_chat_id = cfg["TARGET_CHAT_ID"]
        if raw_chat_id is None or raw_chat_id == "":
            sys.stderr.write("TARGET_CHAT_ID не задан в коде и в окружении\n")
            sys.exit(1)
        try:
            cfg["TARGET_CHAT_ID"] = int(raw_chat_id)
        except (ValueError, TypeError):
            sys.stderr.write("TARGET_CHAT_ID должен быть целым числом\n")
            sys.exit(1)

        try:
            cfg["ZABBIX_GRAPH_PERIOD"] = int(cfg["ZABBIX_GRAPH_PERIOD"])
        except (ValueError, TypeError):
            sys.stderr.write("ZABBIX_GRAPH_PERIOD должен быть целым числом секунд\n")
            sys.exit(1)

        return cfg
