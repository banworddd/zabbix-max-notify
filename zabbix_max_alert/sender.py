# -*- coding: utf-8 -*-
"""
Отправка оповещений в мессенджер Макс через Bot API.

Формирует текст из события (парсер + форматтер), при необходимости загружает
график из Zabbix и отправляет в заданный чат: сначала текст (send_message),
затем при наличии — изображение (send_photo или send_document).
"""

import logging
import sys
from typing import Any, Dict, Optional

from maxapi import Bot
from maxapi.types import InputMediaBuffer
from maxapi.types.input_media import UploadType

from zabbix_max_alert.models import EventData
from zabbix_max_alert.parser import ZabbixMessageParser
from zabbix_max_alert.formatter import AlertMessageFormatter
from zabbix_max_alert.graphs import ZabbixGraphFetcher

try:
    from maxapi.enums.parse_mode import ParseMode
except Exception:
    ParseMode = None


class MaxAlertSender:
    """
    Отправитель оповещений Zabbix в чат Макс.

    Координирует разбор сообщения (ZabbixMessageParser), форматирование
    (AlertMessageFormatter), опциональную загрузку графика (ZabbixGraphFetcher)
    и отправку через maxapi.Bot. Текст отправляется всегда; график — только
    если ENABLE_GRAPH включён и удалось получить PNG. Ошибка отправки графика
    не отменяет успешную доставку текста.
    """

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        Args:
            config: Словарь конфигурации с BOT_TOKEN, TARGET_CHAT_ID, TEXT_MODE,
                а также параметрами для парсера/форматтера/графиков (ZABBIX_*, ENABLE_GRAPH).
        """
        self._config = config
        self._log = logging.getLogger("zabbix_max_alert.sender")
        self._parser = ZabbixMessageParser()
        self._formatter = AlertMessageFormatter()
        self._graph_fetcher = ZabbixGraphFetcher(config)

    async def send_alert(self, subject: str, raw_message: str) -> bool:
        """
        Разбирает сообщение, форматирует текст, при необходимости загружает график
        и отправляет всё в TARGET_CHAT_ID.

        Args:
            subject: Тема оповещения (второй аргумент вызова скрипта Zabbix).
            raw_message: Тело сообщения (третий аргумент).

        Returns:
            True при успешной отправке текста; False при исключении (ошибка пишется в stderr).
        """
        self._log.info("Send alert start. chat_id=%s text_mode=%s subject=%r message_len=%s",
                       self._config.get("TARGET_CHAT_ID"),
                       self._config.get("TEXT_MODE"),
                       subject,
                       len(raw_message or ""))
        event = self._parser.parse(raw_message)
        self._log.debug("Parsed event. name=%r host=%r severity=%r eventid=%r triggerid=%r itemid=%r triggerurl=%r",
                        event.name, event.host, event.severity, event.eventid, event.triggerid, event.itemid, event.triggerurl)
        message_text = self._formatter.format(
            subject=subject,
            event=event,
            mode=self._config.get("TEXT_MODE", "max_markdown"),
        )
        parse_mode = self._parse_mode_value()
        self._log.debug("Formatted message. length=%s parse_mode=%r", len(message_text), parse_mode)

        bot = Bot(token=self._config["BOT_TOKEN"])
        try:
            await bot.send_message(
                chat_id=self._config["TARGET_CHAT_ID"],
                text=message_text,
                parse_mode=parse_mode,
            )
            self._log.info("Send text success.")

            graph_bytes = self._graph_fetcher.fetch_png(event)
            if graph_bytes:
                self._log.info("Graph downloaded. bytes=%s. Sending media...", len(graph_bytes))
                await self._send_photo_or_document(bot, graph_bytes)
                self._log.info("Media send attempt finished.")
            else:
                self._log.info("Graph not sent (not enabled / not available / not PNG). See graphs log for details.")
            return True
        except Exception as err:
            self._log.exception("Send alert failed.")
            sys.stderr.write(f"Ошибка отправки в MAX: {err}\n")
            return False
        finally:
            if hasattr(bot, "session") and bot.session:
                await bot.session.close()

    def _parse_mode_value(self) -> Optional[Any]:
        """Возвращает значение parse_mode для Bot.send_message (markdown/html или None)."""
        mode = (self._config.get("TEXT_MODE") or "").strip().lower()
        if mode == "max_markdown":
            return ParseMode.MARKDOWN if ParseMode else "markdown"
        if mode == "html":
            return ParseMode.HTML if ParseMode else "html"
        return None

    async def _send_photo_or_document(self, bot: Bot, image_bytes: bytes) -> None:
        """
        Отправляет изображение в тот же чат как вложение (InputMediaBuffer).
        Игнорирует ошибки отправки медиа, чтобы не отменять успех доставки текста.
        """
        try:
            media = InputMediaBuffer(
                buffer=image_bytes,
                filename="graph.png",
                type=UploadType.IMAGE,
            )
            self._log.debug("Sending graph as attachment via send_message().")
            await bot.send_message(
                chat_id=self._config["TARGET_CHAT_ID"],
                attachments=[media],
            )
        except Exception:
            self._log.exception("Media send failed (ignored).")
            pass
