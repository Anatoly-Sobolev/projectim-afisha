"""Build the standalone Pages HTML from the source event records."""

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from string import Template
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
FORMATS = {"offline": "Очно", "online": "Онлайн", "hybrid": "Гибрид"}
STATUSES = {"scheduled": "Запланировано", "held": "Состоялось", "cancelled": "Отменено", "postponed": "Перенесено"}
PRIORITIES = {"high": "Высокая", "medium": "Средняя", "low": "Низкая"}
COVERAGE = {"feature": "Отдельный материал", "digest": "Включить в подборку", "watch": "Наблюдать"}
IMAGE_KINDS = {"generated": "Сгенерированная иллюстрация", "photo": "Фотография"}
ASSET_NAME = re.compile(r"[a-z0-9][a-z0-9-]*\.(?:webp|jpe?g|png)")


def require_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} должно содержать текст")


def require_link(value):
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("ссылка должна вести на публичный HTTPS-источник")


def read_event(file):
    event = json.loads(file.read_text(encoding="utf-8"))
    slug = event["id"]
    if slug != file.stem or not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("ID должен совпадать с именем файла и иметь вид ГГГГ-ММ-ДД-название")
    for field in ("title", "category", "city", "organizer", "description", "access"):
        require_text(event[field], field)
    for field in ("time", "venue", "address", "outcome"):
        if event.get(field) is not None:
            require_text(event[field], field)
    for field in ("start", "end", "checkedOn"):
        value = event[field]
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError(f"{field} должно иметь формат ГГГГ-ММ-ДД")
    if event["end"] < event["start"]:
        raise ValueError("окончание раньше начала")
    if event["format"] not in FORMATS or event["status"] not in STATUSES:
        raise ValueError("неизвестный формат или статус события")
    if event["status"] == "held" and not event.get("outcome"):
        raise ValueError("для состоявшегося события укажите подтверждённый итог")
    if not isinstance(event["sources"], list) or not event["sources"]:
        raise ValueError("нужен хотя бы один публичный источник")
    for source in event["sources"]:
        require_text(source["label"], "название источника")
        require_link(source["url"])
    artwork = event["image"]
    require_text(artwork["alt"], "описание обложки")
    if not ASSET_NAME.fullmatch(artwork["file"]) or not (SITE / "assets" / "covers" / artwork["file"]).is_file():
        raise ValueError("нужен локальный файл обложки в docs/assets/covers")
    if artwork["kind"] not in IMAGE_KINDS:
        raise ValueError("укажите, фотография это или иллюстрация")
    if artwork["kind"] == "photo":
        require_text(artwork["credit"], "автор или правообладатель фото")
        require_text(artwork["usage"], "основание для публикации фото")
        require_link(artwork["source"])
    edit = event["editorial"]
    if edit["priority"] not in PRIORITIES or edit["coverage"] not in COVERAGE:
        raise ValueError("укажите важность и рекомендацию об освещении")
    for field in ("audience", "tone", "angle", "format", "timing", "verify"):
        require_text(edit[field], f"editorial.{field}")
    return event


def load_events():
    records = []
    used_images = set()
    for file in sorted((ROOT / "events").glob("*.json")):
        try:
            event = read_event(file)
            if event["image"]["file"] in used_images:
                raise ValueError("обложка уже используется в другой карточке")
            used_images.add(event["image"]["file"])
            records.append(event)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise SystemExit(f"{file.name}: {exc}") from exc
    return sorted(records, key=lambda event: (event["start"], event["id"]))


def date_labels(first, last):
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    start_month = MONTHS[start.month - 1]
    end_month = MONTHS[end.month - 1]
    if start == end:
        return str(start.day), start_month, f"{start.day} {start_month} {start.year}"
    if (start.year, start.month) == (end.year, end.month):
        days = f"{start.day}–{end.day}"
        return days, start_month, f"{days} {start_month} {start.year}"
    if start.year == end.year:
        return f"{start.day}–{end.day}", f"{start_month} / {end_month}", f"{start.day} {start_month} – {end.day} {end_month} {end.year}"
    return f"{start.day}–{end.day}", f"{start_month} / {end_month}", f"{start.day} {start_month} {start.year} – {end.day} {end_month} {end.year}"


def fields_markup(fields):
    return "".join(f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>" for label, value in fields)


def render_event(event):
    slug = event["id"]
    start, end = event["start"], event["end"]
    days, month, full_date = date_labels(start, end)
    state = event["status"]
    is_online = event["format"] == "online"
    location = " • ".join(value for value in (event["city"], event.get("venue"), event.get("address")) if value)
    if not is_online and not event.get("address"):
        location += " • адрес уточняется"
    artwork = event["image"]
    credit = escape(IMAGE_KINDS[artwork["kind"]])
    if artwork["kind"] == "photo":
        credit += f' · <a href="{escape(artwork["source"])}">{escape(artwork["credit"])}</a>'
    edit = event["editorial"]
    sources = "".join(f'<li><a href="{escape(source["url"])}">{escape(source["label"])}</a></li>' for source in event["sources"])
    event_fields = [
        ("Когда", full_date + (f' · {event["time"]}' if event.get("time") else "")),
        ("Где", location),
        ("Организаторы", event["organizer"]),
        ("Участие", event["access"]),
    ]
    if event.get("outcome"):
        event_fields.append(("Итоги", event["outcome"]))
    editorial_fields = [
        ("Важность", PRIORITIES[edit["priority"]]),
        ("Освещение", COVERAGE[edit["coverage"]]),
        ("Аудитория", edit["audience"]),
        ("Тон", edit["tone"]),
        ("Ракурс", edit["angle"]),
        ("Формат", edit["format"]),
        ("Когда выпустить", edit["timing"]),
        ("Что проверить", edit["verify"]),
    ]
    _, _, checked = date_labels(event["checkedOn"], event["checkedOn"])
    return f"""
      <article class="event" id="{slug}" aria-labelledby="{slug}-title"
        data-start="{start}" data-end="{end}" data-status="{state}" data-format="{event['format']}">
        <figure class="event-art">
          <img src="assets/covers/{artwork['file']}" alt="{escape(artwork['alt'])}" width="1200" height="800">
          <time class="date-ticket" datetime="{start}" aria-label="{full_date}"><strong>{days}</strong><span>{month}</span></time>
          <figcaption>{credit}</figcaption>
        </figure>
        <div class="event-content">
          <div class="event-meta"><span class="category">{escape(event['category'])}</span><span>{FORMATS[event['format']]}</span></div>
          <h3 id="{slug}-title">{escape(event['title'])}</h3>
          <p class="location">{escape(location)}</p>
          <p class="event-summary">{escape(event['description'])}</p>
          <div class="event-labels">
            <span class="event-state">{STATUSES[state]}</span>
            <span class="coverage">{COVERAGE[edit['coverage']]}</span>
          </div>
          <details>
            <summary><span>Детали и идеи для СММ</span><span class="plus" aria-hidden="true"></span></summary>
            <div class="detail-body">
              <dl>{fields_markup(event_fields)}</dl>
              <h4>Как осветить</h4>
              <dl>{fields_markup(editorial_fields)}</dl>
              <h4>Источники</h4>
              <ul>{sources}</ul>
              <p class="checked">Проверено {checked} <a href="#{slug}">Ссылка на карточку</a></p>
            </div>
          </details>
        </div>
      </article>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="проверить данные и актуальность HTML")
    args = parser.parse_args()
    events = load_events()
    template = Template((ROOT / "scripts" / "index.template.html").read_text(encoding="utf-8"))
    result = template.substitute(event_cards="".join(render_event(event) for event in events))
    output = SITE / "index.html"
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != result:
            raise SystemExit("docs/index.html устарел. Запустите python scripts/build.py.")
    else:
        output.write_text(result, encoding="utf-8", newline="\n")
    print(f"Карточек: {len(events)}")


if __name__ == "__main__":
    main()
