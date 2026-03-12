# -*- coding: utf-8 -*-
"""
Настройка логирования в файл для Zabbix → MAX notifier.

Цели:
    - Писать подробный лог в файл (удобно разбирать проблемы на сервере).
    - Не светить секреты (токены/пароли).
    - Не раздувать файл бесконечно (ротация).

Конфигурация через переменные окружения:
    LOG_FILE   — путь к файлу лога. По умолчанию: ./zabbix-max-bot.log (в корне проекта).
    LOG_LEVEL  — уровень логирования: DEBUG/INFO/WARNING/ERROR. По умолчанию: INFO.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional


def setup_logging(project_root: Path, log_file: Optional[str], log_level: str = "INFO") -> logging.Logger:
    """
    Инициализирует root-логгер с выводом в файл (RotatingFileHandler).

    Важно: функция безопасна при повторном вызове (не добавляет дублирующиеся handlers).

    Args:
        project_root: Корень проекта, используется для дефолтного пути лога.
        log_file: Путь к логу из env (LOG_FILE) или None.
        log_level: Уровень логирования из env (LOG_LEVEL).

    Returns:
        Экземпляр root-логгера.
    """
    logger = logging.getLogger()

    # Если логгер уже настроен — не плодим handlers.
    if getattr(logger, "_zabbix_max_alert_configured", False):
        return logger

    level = getattr(logging, (log_level or "INFO").strip().upper(), logging.INFO)
    logger.setLevel(level)

    logfile_path = Path(log_file).expanduser() if log_file else (project_root / "zabbix-max-bot.log")
    try:
        logfile_path.parent.mkdir(parents=True, exist_ok=True)

        handler = RotatingFileHandler(
            filename=str(logfile_path),
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=5,
            encoding="utf-8",
        )
        formatter = logging.Formatter(
            fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.setLevel(level)

        logger.addHandler(handler)
        setattr(logger, "_zabbix_max_alert_configured", True)
        logger.debug("Logging initialized. file=%s level=%s", logfile_path, logging.getLevelName(level))
    except Exception:
        # Если нет прав на запись в файл или другая ошибка — не падаем,
        # а ограничиваемся стандартным stderr-логированием.
        # Важно не ломать отправку уведомления из-за проблем с логами.
        if not logger.handlers:
            stream_handler = logging.StreamHandler()
            stream_handler.setLevel(level)
            logger.addHandler(stream_handler)
        setattr(logger, "_zabbix_max_alert_configured", True)
        logger.warning(
            "Failed to initialize file logging to %s. Falling back to stderr-only logging.",
            logfile_path,
        )
    return logger

