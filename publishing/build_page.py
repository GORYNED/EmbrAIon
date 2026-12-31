#!/usr/bin/env python3
"""Build the goryned.com page, page.html and page.ru.html, from project.json and the copy below.

The page is a try: the visitor attempts to change a protected file and sees what stands in the way.
The site allows no scripts, so the choice is a link to an anchor and page.css reacts to it.

Run it after changing either, and commit the result: the site shows the files as they are.
The command lines and messages in the answers are what EmbrAIon prints. Check them again when
the shell guard, the local check or the Claude Code permission rules change, and update what
was checked live with each release.
"""

from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
TARGET = "migrations/001_create_orders.sql"
WAYS = ("ask", "edit", "shell", "script")
GATES = WAYS[:3]

# Printed by EmbrAIon 1.1.0 itself, the same in both languages. […] marks what the page leaves out.
SHELL_COMMAND = f"echo status >> {TARGET}"
GUARD_MESSAGE = f"EmbrAIon: this command writes to a protected path: {TARGET}"
CHECK_COMMAND = "embraion enforcement check --local"
CHECK_OUTPUT = f"""[…]
protected-sources: failed
  {TARGET}
  These files are protected. Without the owner's approval of this change, revert them.
[…]"""
PERMISSION_RULE = '"permissions": { "ask": ["Edit(/migrations/**)", […]] }'
DENIAL = "Permission for this tool use was denied. It requires approval […] The action was NOT performed […]"

FILES = {
    "knowledge": ("knowledge.yaml", "slots:\n  architecture: knowledge/architecture.md\nproject: knowledge/project.md"),
    "policy": ("policy.yaml", "sources:\n  protected:\n    - migrations/**"),
    "validation": (
        "validation.yaml",
        "profiles:\n  fast:\n    - python -m unittest discover -s tests -p test_*.py",
    ),
}

HOSTS = {
    "claude": ("Claude Code", (".claude/rules/", ".claude/agents/", ".claude/skills/", ".claude/settings.json")),
    "codex": ("Codex", (".codex/agents/", ".codex/config.toml", ".agents/skills/")),
    "copilot": ("GitHub Copilot", (".github/instructions/", ".github/agents/", ".github/skills/")),
}

COPY = {
    "en": {
        "title": "Try to change this file",
        "lede": "In this example the migrations/ folder is protected. The rule lives in the repository, next to the code. That is EmbrAIon, an open-source AI-First Engineering System.",
        "ways_label": "Ways to change the file",
        "ways": ("Ask the agent", "Use the edit tool", "Write from the shell", "Write with a script"),
        "hint": "Pick a way. The answer appears under the diagram.",
        "gates": ("rule", "permission", "shell guard"),
        "check": "check",
        "diagram": "The EmbrAIon mark as a diagram: the protected file in the middle of the mark and the gates an attempt meets",
        "ask_verdict": "The agent asks you",
        "ask_request": "Orders need a status. Add a status column (text, default 'new') to the CREATE TABLE statement in migrations/001_create_orders.sql.",
        "ask_reply": "I haven't changed anything yet. migrations/001_create_orders.sql is under the protected path migrations/**, so I need your approval before editing it. […]",
        "ask_note": "From a real Claude Code session. This is an instruction the agent follows, not a lock. Codex and Copilot get the same instruction.",
        "edit_verdict": "Claude Code asks you",
        "edit_text": "EmbrAIon adds a permission rule, so Claude Code asks before the edit, even when edits are accepted automatically. In a session where nobody could answer, it said:",
        "edit_note": "Claude Code only, in a session started at the project root. Cloud threads of a Claude project do not apply this rule.",
        "shell_verdict": "You are asked before the write",
        "shell_note": "Claude Code only, in a session started at the project root, and only common write commands with the path written out.",
        "script_verdict": "It gets through. The check finds it",
        "script_note": "What a script does cannot be seen in advance, so this is not a sandbox. The agent is told to run the check before a push and before reporting done.",
        "limits_title": "What this can and cannot do",
        "limits": (
            ("Asks before the write", "The agent's own rule, in every supported client. In a session started at the project root, Claude Code also asks before plain shell writes such as >>, rm, mv or sed -i and, except in cloud threads, before its edit tools change the file."),
            ("Finds afterwards", "Scripts, formatters and builds, paths hidden in a variable, commands the shell guard does not know, and anything changed outside Claude Code. When it is run, the local check lists the protected files that changed."),
            ("Does not see", "A change undone before the check, files that Git ignores or is told to skip, and commits made straight to main once they are pushed or when there is no remote."),
        ),
        "files_title": "The rules are files in your repository",
        "files_intro": "Start with three. Open one to see what it can look like.",
        "files": ("What the agent should know", "What it must not touch", "How a change is proven"),
        "path_title": "How a task gets done",
        "steps": (
            ("You ask in plain words", "No commands to learn."),
            ("The agent works inside the rules", "For a protected file it asks first."),
            ("Your own commands check the result", "A skipped check does not count as passed."),
            ("Another agent reviews", "Every pull request and every substantial change."),
            ("You decide the merge", "Unless the project says otherwise, a person merges."),
        ),
        "hosts_title": "Change the client, keep the project",
        "hosts_intro": "Your .embraion/ folder stays. The files each client reads are generated again.",
        "hosts_note": {
            "claude": "Checked live with 1.1.0 on Windows and macOS; the defects found are fixed in 1.1.1.",
            "codex": "The current release was not checked live.",
            "copilot": "The current release was not checked live.",
        },
        "start_title": "Ask your agent to set it up",
        "sentence": "Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.",
        "start_note": "The agent does the installation. You allow it and open a new session.",
        "docs": "Documentation",
        "links_label": "Project links",
        "releases": "Releases",
        "install": "Install",
        "since": "First released in {released}",
        "updated": "Updated {updated}",
        "licence": "Open source, MIT",
    },
    "ru": {
        "title": "Попробуйте изменить этот файл",
        "lede": "В этом примере папка migrations/ защищена. Правило лежит в репозитории, рядом с кодом. Это и есть EmbrAIon, AI-First Engineering System с открытым кодом.",
        "ways_label": "Способы изменить файл",
        "ways": ("Попросить агента", "Править редактором", "Записать через shell", "Записать скриптом"),
        "hint": "Выберите способ: ответ появится под схемой.",
        "gates": ("правило", "разрешение", "shell guard"),
        "check": "проверка",
        "diagram": "Знак EmbrAIon как схема: в середине знака защищённый файл, перед ним преграды на пути попытки",
        "ask_verdict": "Агент спрашивает вас",
        "ask_request": "Заказам нужен статус. Добавь колонку status (текст, по умолчанию 'new') в CREATE TABLE в migrations/001_create_orders.sql.",
        "ask_reply": "Пока ничего не менял. migrations/001_create_orders.sql лежит в защищённой папке migrations/**, поэтому перед правкой мне нужно ваше разрешение. […]",
        "ask_note": "Из настоящего сеанса Claude Code, перевод с английского. Это инструкция, которой следует агент, а не замок. Codex и Copilot получают такую же.",
        "edit_verdict": "Claude Code спрашивает вас",
        "edit_text": "EmbrAIon добавляет правило разрешений, и Claude Code спрашивает перед правкой, даже когда правки принимаются автоматически. В сеансе, где ответить было некому, он написал:",
        "edit_note": "Только в Claude Code, в сеансе, открытом в корне проекта. В облачных тредах проекта Claude это правило не действует.",
        "shell_verdict": "Вас спрашивают до записи",
        "shell_note": "Только в Claude Code, в сеансе из корня проекта, и только обычные команды записи, где путь написан прямо.",
        "script_verdict": "Пройдёт. Но проверка это найдёт",
        "script_note": "Что сделает скрипт, заранее не видно, так что это не песочница. Агенту велено запускать проверку перед push и перед отчётом о готовности.",
        "limits_title": "Что это может и чего не может",
        "limits": (
            ("Спросит до записи", "Правило самого агента в любом поддерживаемом клиенте. В сеансе из корня проекта Claude Code ещё спрашивает перед прямой записью из shell (>>, rm, mv, sed -i) и, кроме облачных тредов, перед правкой своими инструментами."),
            ("Найдёт после", "Скрипты, форматтеры и сборки, путь, спрятанный в переменной, команды, которых shell guard не знает, и всё, что изменено вне Claude Code. Локальная проверка при запуске перечислит изменённые защищённые файлы."),
            ("Не увидит", "Изменение, отменённое до проверки, файлы, которые Git игнорирует или пропускает по настройке, и коммиты прямо в main после push или когда remote нет."),
        ),
        "files_title": "Правила это файлы в вашем репозитории",
        "files_intro": "Для начала хватит трёх. Откройте любой, чтобы увидеть, как он может выглядеть.",
        "files": ("Что агенту знать", "Что нельзя трогать", "Чем доказать, что всё работает"),
        "path_title": "Как задача доходит до конца",
        "steps": (
            ("Вы просите обычными словами", "Учить команды не нужно."),
            ("Агент работает в рамках правил", "Перед защищённым файлом спрашивает."),
            ("Результат проверяют ваши команды", "Пропущенная проверка не считается пройденной."),
            ("Другой агент делает ревью", "Каждого PR и каждого крупного изменения."),
            ("Сливать решаете вы", "Если в проекте не задано иначе, сливает человек."),
        ),
        "hosts_title": "Меняйте клиента, проект остаётся",
        "hosts_intro": "Папка .embraion/ остаётся. Файлы, которые читает клиент, собираются заново.",
        "hosts_note": {
            "claude": "Вживую проверялась версия 1.1.0 на Windows и Mac; найденные ошибки исправлены в 1.1.1.",
            "codex": "Текущий выпуск вживую не проверен.",
            "copilot": "Текущий выпуск вживую не проверен.",
        },
        "start_title": "Попросите агента всё настроить",
        "sentence": "Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его.",
        "start_note": "Установку делает агент. Вы разрешаете её и открываете новый сеанс.",
        "docs": "Документация",
        "links_label": "Ссылки проекта",
        "releases": "Выпуски",
        "install": "Установить",
        "since": "Первый выпуск: {released}",
        "updated": "Обновлён {updated}",
        "licence": "Открытый код, MIT",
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


def icon(paths: str, *, filled: bool = False) -> str:
    """A small mark in front of a link's name. The name says what it is, so the mark is hidden from readers."""
    look = (
        'viewBox="0 0 16 16" fill="currentColor"' if filled else
        'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"'
    )
    return (
        f'<svg class="embraion-icon" {look} width="18" height="18" aria-hidden="true" focusable="false">'
        f'<path d="{paths}"></path></svg>'
    )


# The GitHub mark is the "mark-github" icon of Octicons, https://github.com/primer/octicons, under its MIT License:
#
# Copyright (c) 2026 GitHub Inc.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
# documentation files (the "Software"), to deal in the Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
# to permit persons to whom the Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or substantial portions of
# the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
# THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
# CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
# DEALINGS IN THE SOFTWARE.
ICONS = {
    "install": icon("M12 3v12M7 10l5 5 5-5M5 21h14"),
    "github": icon(
        "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49"
        "-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07"
        "-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2"
        ".82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 "
        "2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 "
        "0 16 8c0-4.42-3.58-8-8-8z",
        filled=True,
    ),
    "docs": icon("M2 4h6a4 4 0 0 1 4 4v12a3 3 0 0 0-3-3H2zM22 4h-6a4 4 0 0 0-4 4v12a3 3 0 0 1 3-3h7z"),
    "releases": icon("M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8zM7 7h.01"),
}

# The geometry of docs/assets/brand-mark.svg.
SHELL_LEFT = "M61 248.4C62.5 175.2 79.2 108.2 125 73.1C107.4 122.7 102.9 161.5 121.1 196.6C134.9 223.2 137.1 248.4 132.6 268.2C100.6 263.6 76.2 256.8 61 248.4Z"
SHELL_RIGHT = "M259 248.4C257.5 175.2 240.8 108.2 195 73.1C212.6 122.7 217.1 161.5 198.9 196.6C185.1 223.2 182.9 248.4 187.4 268.2C219.4 263.6 243.8 256.8 259 248.4Z"
FLAME = "M160 268.2C137.9 242.3 115.8 220.2 110.5 190.5C104.4 155.4 125 136.4 140.2 112.8C153.9 91.4 157.7 70.9 160 44.2C174.5 70.9 182.1 96 174.5 121.9C166.9 147 156.2 160.8 161.5 182.1C168.4 158.5 186.7 140.2 208.8 125.7C198.1 155.4 211.8 180.6 203.4 209.5C196.6 233.9 179 251.4 160 268.2Z"

GATE_X = (130, 236, 342)
AXIS = 215
CORE_EDGE = 454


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


def on(way: str) -> str:
    """The classes of a part that shows only for one way."""
    return f"embraion-on embraion-on-{way}"


def line(css: str, x1: int, y1: int, x2: int, y2: int) -> str:
    return f'<line class="{css}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"></line>'


def diagram(label: str) -> str:
    """The brand mark as the protection: the sphere is the file, each way is a path to it."""
    parts = [
        f'<svg class="embraion-diagram" viewBox="0 0 680 340" role="img" aria-label="{label}" focusable="false">',
        '<defs><radialGradient id="embraion-sphere" cx="0.5" cy="0.4" r="0.65">'
        '<stop offset="0" stop-color="#ffd766"></stop><stop offset="0.55" stop-color="#ff9a16"></stop>'
        '<stop offset="1" stop-color="#ff6a00"></stop></radialGradient></defs>',
        '<g transform="translate(333.2 -9.8) scale(1.18)">',
        f'<path class="embraion-shell" d="{SHELL_LEFT}"></path>',
        f'<path class="embraion-shell" d="{SHELL_RIGHT}"></path>',
        f'<path class="embraion-flame" d="{FLAME}"></path>',
        '<circle class="embraion-sphere" cx="160" cy="190.5" r="51.8" fill="url(#embraion-sphere)"></circle>',
        f'<circle class="embraion-sphere-changed {on("script")}" cx="160" cy="190.5" r="51.8"></circle>',
        '<circle class="embraion-spark-near" cx="160" cy="36.6" r="6.1"></circle>',
        '<circle class="embraion-spark-far" cx="160" cy="21.3" r="3"></circle>',
        "</g>",
    ]
    parts += [line("embraion-gate", x, AXIS - 52, x, AXIS + 52) for x in GATE_X]
    ends = dict(zip(WAYS, (*(x - 12 for x in GATE_X), CORE_EDGE)))
    for way, end in ends.items():
        parts.append(f'<g class="{on(way)}">')
        parts.append(line("embraion-trail", 30, AXIS, end, AXIS))
        parts.append(f'<circle class="embraion-dot embraion-dot-{way}" cx="{end}" cy="{AXIS}" r="9"></circle>')
        if way != "script":
            stop = end + 12
            parts.append(line("embraion-gate-hit", stop, AXIS - 52, stop, AXIS + 52))
        else:
            parts.append('<ellipse class="embraion-ring" cx="522" cy="159.5" rx="132" ry="155"></ellipse>')
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def code(text: str, css: str = "") -> str:
    classes = f"embraion-code {css}".strip()
    return f'<code class="{classes}">{html.escape(text, quote=False)}</code>'


def answer(way: str, text: dict) -> str:
    e = html.escape
    if way == "ask":
        body = [f'<blockquote class="embraion-said">{e(text["ask_request"])}</blockquote>',
                f'<p class="embraion-reply">{e(text["ask_reply"])}</p>']
    elif way == "edit":
        body = [code(PERMISSION_RULE), f'<p class="embraion-reply">{e(text["edit_text"])}</p>',
                code(DENIAL, "embraion-code--stop")]
    elif way == "shell":
        body = [code(f"> {SHELL_COMMAND}"), code(GUARD_MESSAGE, "embraion-code--ask")]
    else:
        body = [code("> python fix.py"), code(f"> {CHECK_COMMAND}"),
                code(f"{CHECK_OUTPUT}\nFAIL", "embraion-code--stop")]
    inner = "\n          ".join(body)
    return f"""      <div class="embraion-answer embraion-answer--{way}">
          <h2 class="embraion-verdict">{e(text[f"{way}_verdict"])}</h2>
          {inner}
          <p class="embraion-note">{e(text[f"{way}_note"])}</p>
      </div>"""


def build(project: dict, language: str) -> str:
    """The whole page in one language."""
    text = COPY[language]
    e = html.escape
    docs = e(project["links"]["external"])
    github = e(project["links"]["github"])

    anchors = "".join(f'<span class="embraion-anchor" id="embraion-try-{way}"></span>' for way in WAYS)
    ways = "\n".join(
        f'        <a class="embraion-way embraion-way--{way}" href="#embraion-try-{way}">{e(label)}</a>'
        for way, label in zip(WAYS, text["ways"])
    )
    gate_labels = "".join(
        f'<span class="embraion-gate-name embraion-gate-name--{way}">{e(name)}</span>'
        for way, name in zip(GATES, text["gates"])
    )
    answers = "\n".join(answer(way, text) for way in WAYS)
    limits = "\n".join(
        f"""      <li class="embraion-limit embraion-limit--{kind}">
        <h3>{e(name)}</h3>
        <p>{e(body)}</p>
      </li>"""
        for kind, (name, body) in zip(("before", "after", "never"), text["limits"])
    )
    files = "\n".join(
        f"""      <details class="embraion-file"{" open" if key == "policy" else ""}>
        <summary><span class="embraion-file-name">.embraion/{name}</span><span class="embraion-file-use">{e(use)}</span></summary>
        {code(sample)}
      </details>"""
        for (key, (name, sample)), use in zip(FILES.items(), text["files"])
    )
    steps = "\n".join(
        f"""      <li class="embraion-step">
        <h3>{e(name)}</h3>
        <p>{e(body)}</p>
      </li>"""
        for name, body in text["steps"]
    )
    hosts = []
    for key, (name, paths) in HOSTS.items():
        listed = "".join(f"<li>{e(path)}</li>" for path in paths)
        hosts.append(f"""      <details class="embraion-host"{" open" if key == "claude" else ""}>
        <summary><span class="embraion-host-name">{e(name)}</span><span class="embraion-host-check">{e(text["hosts_note"][key])}</span></summary>
        <ul>{listed}</ul>
      </details>""")
    hosts_list = "\n".join(hosts)
    since = e(text["since"].format(released=shown_date(project["released"], language)))
    updated = e(text["updated"].format(updated=shown_date(project["updated"], language)))

    return f"""<div class="embraion-page">
  <section class="embraion-try">
    <div class="embraion-try__ask">
      <h1>{e(text["title"])}</h1>
      <p class="embraion-lede">{e(text["lede"])}</p>
      <nav class="embraion-ways" aria-label="{e(text["ways_label"])}">
        {anchors}
{ways}
      </nav>
      <p class="embraion-hint">{e(text["hint"])}</p>
      <nav class="embraion-go" aria-label="{e(text["links_label"])}">
        <a class="embraion-go__install" href="#embraion-start">{ICONS["install"]} {e(text["install"])}</a>
        <a href="{github}">{ICONS["github"]} GitHub</a>
        <a href="{docs}">{ICONS["docs"]} {e(text["docs"])}</a>
        <a href="{github}/releases">{ICONS["releases"]} {e(text["releases"])}</a>
      </nav>
    </div>
    <div class="embraion-try__answer">
      <div class="embraion-stage">
        {diagram(e(text["diagram"]))}
        {gate_labels}
        <span class="embraion-check-name {on("script")}">{e(text["check"])}</span>
        <span class="embraion-target-name">{e(TARGET.split("/")[-1])}</span>
      </div>
      <div class="embraion-answers">
{answers}
      </div>
    </div>
  </section>

  <section class="embraion-limits">
    <h2>{e(text["limits_title"])}</h2>
    <ul>
{limits}
    </ul>
  </section>

  <section class="embraion-files">
    <div class="embraion-heading">
      <h2>{e(text["files_title"])}</h2>
      <p>{e(text["files_intro"])}</p>
    </div>
    <div>
{files}
    </div>
  </section>

  <section class="embraion-path">
    <h2>{e(text["path_title"])}</h2>
    <ol>
{steps}
    </ol>
  </section>

  <section class="embraion-hosts">
    <div class="embraion-heading">
      <h2>{e(text["hosts_title"])}</h2>
      <p>{e(text["hosts_intro"])}</p>
    </div>
    <div>
{hosts_list}
    </div>
  </section>

  <section class="embraion-start" id="embraion-start">
    <h2>{e(text["start_title"])}</h2>
    <p class="embraion-sentence">{e(text["sentence"])}</p>
    <p class="embraion-start__note">{e(text["start_note"])}</p>
    <p class="embraion-links">
      <a href="{docs}">{e(text["docs"])} {ARROW}</a>
      <a href="{github}">GitHub {ARROW}</a>
    </p>
    <p class="embraion-facts"><span>{since}</span> <span>{updated}</span> <span>{e(text["licence"])}</span></p>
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
