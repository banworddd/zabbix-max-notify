# -*- coding: utf-8 -*-
"""
Точка входа CLI: разбор аргументов, загрузка конфигурации и запуск отправки в Макс.

Вызывается из max_zabbix_alert.py или напрямую при запуске пакета. Ожидает
аргументы командной строки в формате Zabbix: <sendto> <subject> <message>.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

from zabbix_max_alert.config import ConfigLoader
from zabbix_max_alert.logging_setup import setup_logging
from zabbix_max_alert.sender import MaxAlertSender


def main(
    default_bot_token: Optional[str] = None,
    default_target_chat_id: Optional[int] = None,
    default_text_mode: str = "max_markdown",
) -> None:
    """
    Загружает конфиг (с дефолтами для токена и chat_id), читает subject и message
    из sys.argv и выполняет отправку оповещения в Макс.

    Args:
        default_bot_token: Токен бота по умолчанию (если не задан в env).
        default_target_chat_id: ID чата по умолчанию.
        default_text_mode: Режим форматирования (max_markdown, html, plain).

    Exits:
        sys.exit(1) при неверном количестве аргументов или ошибке отправки.
        sys.exit(0) при успехе.
    """
    if len(sys.argv) < 4:
        sys.stderr.write(f"Использование: {sys.argv[0]} <sendto> <subject> <message>\n")
        sys.exit(1)

    project_root = Path(__file__).resolve().parent.parent

    # Подхватываем переменные окружения из .env из корня проекта (если установлен python-dotenv).
    # Если зависимости нет — просто пропускаем (можно экспортировать env вручную).
    try:
        from dotenv import load_dotenv  # type: ignore

        # Важно: Zabbix может запускать скрипт с любым cwd, поэтому берём путь
        # относительно текущего файла модуля.
        load_dotenv(dotenv_path=project_root / ".env")
    except Exception:
        pass

    setup_logging(
        project_root=project_root,
        log_file=os.environ.get("LOG_FILE"),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )

    loader = ConfigLoader(
        default_bot_token=default_bot_token,
        default_target_chat_id=default_target_chat_id,
        default_text_mode=default_text_mode,
    )
    config = loader.load()

    subject = sys.argv[2]
    message = sys.argv[3]

    sender = MaxAlertSender(config)
    success = asyncio.run(sender.send_alert(subject, message))
    sys.exit(0 if success else 1)
