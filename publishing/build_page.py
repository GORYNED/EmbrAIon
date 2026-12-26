#!/usr/bin/env python3
"""Build the goryned.com page, page.html and page.ru.html, from project.json and the copy below.

Run it after changing either, and commit the result: the site shows the files as they are.
"""

from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

FOLDER = Path(__file__).resolve().parent
INSTALL_COMMAND = "pipx install embraion"

COPY = {
    "en": {
        "kicker": "AI-First Engineering System",
        "tagline": "Repository-owned rules for AI-assisted engineering",
        "documentation_action": "Documentation",
        "story_hook": "AI-assisted development becomes fragile when project knowledge, safety rules, routing, and review expectations are scattered across prompts and client settings.",
        "story_body": "EmbrAIon turns those rules into a repository-owned project contract that can be reused across supported AI hosts and validated as part of normal engineering work.",
        "offers_label": "What EmbrAIon offers",
        "offers_title": "Keep the engineering contract with the repository",
        "offers_intro": "The system focuses on three practical layers:",
        "features": [
            ("Repository-owned project contract", "Keeps project knowledge, roles, reusable skills, workflows, and protected-path rules alongside the codebase."),
            ("Validation and enforcement", "Turns important policies and checks into deterministic validation and enforcement instead of prompt-only guidance."),
            ("Portable routing and hosts", "Uses model-agnostic routing and can project the same repository contract to Codex, GitHub Copilot, Claude Code, or a host-neutral Portable bundle."),
        ],
        "versatility_title": "Versatility",
        "versatility_before": "It is distributed as a Python CLI ",
        "versatility_after": " that can be added to Unity, web, Python, and other repositories without shipping inside the finished product runtime.",
        "ready_label": "Stable and usable today",
        "ready_body": "Published releases are installable now. Projects pin exact framework versions so upgrades remain intentional, and since 1.0 the stable commands and project files change incompatibly only in a new major version.",
        "resources_label": "Where to find it",
        "resources_title": "Documentation and source code",
        "documentation_label": "Documentation",
        "repository_label": "GitHub Repository",
        "cta_label": "Try it today",
        "cta_title": "Start with the installation guide.",
        "cta_lead": "Reproducible bugs, missing workflow capabilities, and concrete integration feedback are welcome through GitHub Issues.",
        "cta_feedback": "Feedback, examples, and GitHub stars help shape the next iterations of the framework.",
        "issue_action": "Open an Issue",
        "star_action": "Star on GitHub",
        "facts": ("Release date", "Last update", "Status", "Availability"),
        "status": {"Active": "Active"},
        "access": {"openSource": "Open Source"},
        "tags": {},
    },
    "ru": {
        "kicker": "AI-First Engineering System",
        "tagline": "Правила проекта для ИИ-инструментов в репозитории",
        "documentation_action": "Открыть документацию",
        "story_hook": "Разработка с ИИ становится хрупкой, когда знания о проекте, ограничения доступа и требования к проверке изменений разбросаны по промптам и настройкам инструментов.",
        "story_body": "EmbrAIon хранит эти правила как контракт проекта в репозитории. Его можно использовать в поддерживаемых ИИ-инструментах и проверять в обычном процессе разработки.",
        "offers_label": "Что предлагает EmbrAIon",
        "offers_title": "Храните инженерный контракт рядом с репозиторием",
        "offers_intro": "Система сосредоточена на трёх практических слоях:",
        "features": [
            ("Контракт проекта в репозитории", "Хранит знания о проекте, роли агентов, переиспользуемые навыки, процессы и ограничения на изменение защищённых файлов рядом с кодом."),
            ("Проверка и применение правил", "Позволяет проверять важные правила автоматически, а не полагаться только на инструкции в промпте."),
            ("Поддержка разных ИИ-инструментов", "Позволяет использовать один контракт проекта в Codex, GitHub Copilot и Claude Code, а также формировать переносимый набор инструкций без привязки к одному инструменту."),
        ],
        "versatility_title": "Универсальность",
        "versatility_before": "EmbrAIon распространяется как Python CLI ",
        "versatility_after": ", который можно добавить в Unity, веб, Python и другие репозитории без включения фреймворка в исполняемую часть готового продукта.",
        "ready_label": "Стабильный и уже доступен",
        "ready_body": "Опубликованные релизы уже можно устанавливать. Проекты фиксируют точные версии фреймворка, чтобы обновления оставались осознанными, а с версии 1.0 стабильные команды и файлы проекта меняются несовместимо только в новой мажорной версии.",
        "resources_label": "Где посмотреть",
        "resources_title": "Документация и исходный код",
        "documentation_label": "Документация",
        "repository_label": "GitHub репозиторий",
        "cta_label": "Попробуйте сегодня",
        "cta_title": "Начните с инструкции по установке.",
        "cta_lead": "Сообщите о воспроизводимой ошибке или опишите недостающий сценарий через GitHub Issues.",
        "cta_feedback": "Практические примеры и отзывы помогают выбирать следующие улучшения.",
        "issue_action": "Открыть Issue",
        "star_action": "Поставить звезду на GitHub",
        "facts": ("Дата релиза", "Последнее обновление", "Статус", "Доступность"),
        "status": {"Active": "Активный"},
        "access": {"openSource": "Открытый исходный код"},
        "tags": {"AI": "ИИ", "AI Agents": "ИИ-агенты", "Developer Tools": "Инструменты разработчика"},
    },
}

MONTHS = {
    "en": ("January February March April May June July August September October November December".split(),) * 2,
    "ru": (
        "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split(),
        "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(),
    ),
}

ARROW = (
    '<svg class="embraion-arrow" viewBox="0 0 24 24" width="16" height="16" '
    'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'aria-hidden="true" focusable="false"><path d="M7 17 17 7M7 7h10v10"></path></svg>'
)


def shown_date(value: str, language: str) -> str:
    """"2026-09" or "2026-10-08" as the site writes dates."""
    alone, in_date = MONTHS[language]
    if len(value) == 7:
        year, month = value.split("-")
        return f"{alone[int(month) - 1]} {year}"
    day = date.fromisoformat(value)
    if language == "ru":
        return f"{day.day} {in_date[day.month - 1]} {day.year}"
    return f"{in_date[day.month - 1]} {day.day}, {day.year}"


def build(project: dict, language: str) -> str:
    """The whole page in one language."""
    text = {key: html.escape(value) if isinstance(value, str) else value for key, value in COPY[language].items()}
    e = html.escape
    title = project["title"]
    at = title.index("AI")
    heading = f"{e(title[:at])}<span>{e(title[at:at + 2])}</span>{e(title[at + 2:])}"
    docs = e(project["links"]["external"])
    github = e(project["links"]["github"])
    icon = project["images"]["icon"]

    values = (
        shown_date(project["released"], language),
        shown_date(project["updated"], language),
        text["status"][project["status"]],
        " · ".join([*project["platforms"], text["access"][project["access"]]]),
    )
    facts = "\n".join(
        f"        <div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>" for label, value in zip(text["facts"], values)
    )
    tags = "\n".join(f"        <span>{e(text['tags'].get(tag, tag))}</span>" for tag in project["tags"])

    command = f'<code class="embraion-inline-code">{e(INSTALL_COMMAND)}</code>'
    versatility = f"{e(COPY[language]['versatility_before'])}{command}{e(COPY[language]['versatility_after'])}"
    features = [(e(name), e(body)) for name, body in text["features"]]
    features.append((text["versatility_title"], versatility))
    feature_list = "\n".join(
        f"""      <article class="embraion-feature">
        <div class="embraion-feature__marker" aria-hidden="true">🔹</div>
        <div>
          <h3>{name}</h3>
          <p>{body}</p>
        </div>
      </article>"""
        for name, body in features
    )

    return f"""<div class="embraion-page">
  <section class="embraion-hero">
    <div class="embraion-hero__glow" aria-hidden="true"></div>
    <div class="embraion-hero__content">
      <div class="embraion-kicker"><span class="embraion-spark" aria-hidden="true"></span>{text["kicker"]}</div>
      <h1>{heading}</h1>
      <p class="embraion-tagline">{text["tagline"]}</p>
      <p class="embraion-lede">{e(project["summary"][language])}</p>
      <dl class="embraion-facts">
{facts}
      </dl>
      <div class="embraion-actions">
        <a class="embraion-button embraion-button--primary" href="{docs}">{text["documentation_action"]} {ARROW}</a>
        <a class="embraion-button" href="{github}">GitHub {ARROW}</a>
      </div>
      <div class="embraion-meta">
{tags}
      </div>
    </div>
    <div class="embraion-mark">
      <div class="embraion-mark__ring" aria-hidden="true"></div>
      <img class="embraion-icon" src="{e(icon["path"])}" alt="" aria-hidden="true" width="{icon["width"]}" height="{icon["height"]}" loading="eager" decoding="async">
    </div>
  </section>

  <section class="embraion-story">
    <div class="embraion-story__intro">
      <p class="embraion-story__hook">{text["story_hook"]}</p>
      <p>{text["story_body"]}</p>
    </div>
  </section>

  <section class="embraion-offers">
    <div class="embraion-section__heading">
      <p class="embraion-label">{text["offers_label"]}</p>
      <h2>{text["offers_title"]}</h2>
      <p>{text["offers_intro"]}</p>
    </div>

    <div class="embraion-feature-list">
{feature_list}
    </div>
  </section>

  <section class="embraion-status">
    <p class="embraion-label">{text["ready_label"]}</p>
    <p>{text["ready_body"]}</p>
  </section>

  <section class="embraion-resources">
    <div class="embraion-resources__copy">
      <p class="embraion-label">{text["resources_label"]}</p>
      <h2>{text["resources_title"]}</h2>
    </div>
    <div class="embraion-resource-actions">
      <a class="embraion-resource-card embraion-resource-card--primary" href="{docs}">
        <span aria-hidden="true">🌐</span>
        <span>
          <strong>{text["documentation_label"]}</strong>
          <small>{e(urlparse(project["links"]["external"]).hostname or "")} {ARROW}</small>
        </span>
      </a>
      <a class="embraion-resource-card" href="{github}">
        <span aria-hidden="true">💻</span>
        <span>
          <strong>{text["repository_label"]}</strong>
          <small>{e(urlparse(project["links"]["github"]).path.lstrip("/"))} {ARROW}</small>
        </span>
      </a>
    </div>
  </section>

  <section class="embraion-cta">
    <div class="embraion-cta__copy">
      <p class="embraion-label">{text["cta_label"]}</p>
      <h2>{text["cta_title"]}</h2>
    </div>
    <div class="embraion-cta__body">
      <p class="embraion-cta__lead">{text["cta_lead"]}</p>
      <p class="embraion-cta__feedback">{text["cta_feedback"]}</p>
      <div class="embraion-actions">
        <a class="embraion-button embraion-button--primary" href="{docs}">{text["documentation_action"]} {ARROW}</a>
        <a class="embraion-button embraion-button--dark" href="{github}/issues">{text["issue_action"]} {ARROW}</a>
        <a class="embraion-button embraion-button--dark" href="{github}">{text["star_action"]} {ARROW}</a>
      </div>
    </div>
  </section>
</div>
"""


def main() -> None:
    """Write the pages project.json names."""
    project = json.loads((FOLDER / "project.json").read_text(encoding="utf-8"))
    for language in COPY:
        target = FOLDER / project["page"][language]
        target.write_text(build(project, language), encoding="utf-8", newline="\n")
        print(f"wrote {target.name}")


if __name__ == "__main__":
    main()
