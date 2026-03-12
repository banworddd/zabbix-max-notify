# -*- coding: utf-8 -*-
"""
Форматирование текста оповещения для отправки в Макс.

Собирает из EventData и subject читаемое сообщение на русском: заголовок,
хост, критичность, время, операционные данные, ссылка. Поддерживает
режимы: max_markdown (экранирование и разметка), html, plain.
"""

from datetime import datetime
from zabbix_max_alert.models import EventData, SEVERITY_RU, SEVERITY_EMOJI


def escape_max_markdown(text: str) -> str:
    """
    Экранирует символы разметки MAX markdown (* _ ~ ` и обратный слэш).

    Предотвращает некорректное отображение или ошибки парсера при произвольном
    тексте из Zabbix (название триггера, хост, opdata).
    """
    if not text:
        return text
    escaped = text.replace("\\", "\\\\")
    for ch in ("*", "_", "~", "`"):
        escaped = escaped.replace(ch, f"\\{ch}")
    return escaped


def _severity_to_russian(severity: str) -> str:
    """Возвращает русское название критичности или исходную строку."""
    if not severity:
        return severity
    return SEVERITY_RU.get((severity or "").strip().lower(), severity)


def _severity_emoji(severity: str, subject: str) -> str:
    """
    Выбирает emoji по критичности и типу события (problem/resolved/ok).
    Resolved/OK → ✅, Problem → 🚨, иначе по словарю SEVERITY_EMOJI.
    """
    lower_subj = (subject or "").lower()
    if "resolved" in lower_subj or "ok" in lower_subj:
        return "✅"
    if "problem" in lower_subj:
        return "🚨"
    lower_sev = (severity or "").lower()
    return SEVERITY_EMOJI.get(lower_sev, "ℹ️")


def _format_datetime_display(time_str: str, date_str: str) -> str:
    """
    Возвращает строку «время дд.мм.гггг». Дата приводится к формату дд.мм.гггг
    при возможности (поддерживаются несколько входных форматов).
    """
    time_part = (time_str or "").strip()
    date_part = (date_str or "").strip()
    if not date_part and not time_part:
        return "—"
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            parsed = datetime.strptime(date_part, fmt)
            date_part = parsed.strftime("%d.%m.%Y")
            break
        except ValueError:
            continue
    return f"{time_part} {date_part}".strip() if time_part or date_part else "—"


def _localize_subject(subject: str) -> str:
    """Заменяет префиксы темы на русские: Problem → Проблема, Resolved → Восстановлено и т.д."""
    mapping = {
        "problem:": "Проблема:",
        "resolved:": "Восстановлено:",
        "recovery:": "Восстановлено:",
        "update:": "Обновление:",
    }
    text = subject.strip()
    lower = text.lower()
    for src, dst in mapping.items():
        if lower.startswith(src):
            return dst + text[len(src) :]
    return text


class AlertMessageFormatter:
    """
    Форматирует текст оповещения для мессенджера Макс.

    Использует EventData и subject (тему письма от Zabbix), формирует блоки:
    заголовок с emoji, хост, критичность, время, операционные данные, ссылка.
    Режим max_markdown добавляет разметку и экранирование для MAX; plain — без разметки.
    """

    MODE_MAX_MARKDOWN = "max_markdown"
    MODE_HTML = "html"
    MODE_PLAIN = "plain"

    def format(
        self,
        subject: str,
        event: EventData,
        mode: str = "max_markdown",
    ) -> str:
        """
        Собирает итоговый текст сообщения.

        Args:
            subject: Тема оповещения от Zabbix (например "Problem: ..." или "Resolved: ...").
            event: Данные события (хост, имя, критичность, время, opdata, triggerurl).
            mode: Режим вывода: max_markdown (разметка и экранирование), html, plain.

        Returns:
            Готовая строка для отправки в чат (многострочная).
        """
        emoji = _severity_emoji(event.severity, subject)
        title = event.name.strip() if event.name else _localize_subject(subject)
        host = event.host or "—"
        severity = _severity_to_russian(event.severity) or "—"
        dt = _format_datetime_display(event.time, event.date)
        opdata = event.opdata or "—"
        is_max_md = mode == self.MODE_MAX_MARKDOWN

        if is_max_md:
            lines = [
                f"{emoji} **{escape_max_markdown(title)}**",
                f"🖥 __Хост__: {escape_max_markdown(host)}",
                f"📊 __Критичность__: {escape_max_markdown(severity)}",
                f"🕒 __Время__: {escape_max_markdown(dt)}",
                f"📈 __Опер. данные__: {escape_max_markdown(opdata)}",
            ]
            if event.triggerurl:
                lines.append(f"🔗 __{escape_max_markdown(event.triggerurl)}__")
            return "\n".join(lines).strip()

        lines = [
            f"{emoji} {title}",
            f"🖥 Хост: {host}",
            f"📊 Критичность: {severity}",
            f"🕒 Время: {dt}",
            f"📈 Опер. данные: {opdata}",
        ]
        if event.triggerurl:
            lines.append(f"🔗 {event.triggerurl}")
        return "\n".join(lines).strip()
