# EmbrAIon за 60 секунд

!!! tip "Простыми словами"
    Вы храните правила AI-работы **вместе с репозиторием**. AI-клиент получает сгенерированные native-инструкции, а EmbrAIon хранит project knowledge, safety boundaries, validation и routing в одном повторно используемом контракте проекта.

## Что попросить у агента

> Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его.

Агент установит EmbrAIon, затем изучит проект и запишет его знания, policy и реальные проверки ([Project Bootstrap](../configuration/bootstrap.md)). Вам нужно разрешить установку и открыть новую сессию: см. [что остаётся вам](installation.md#what-remains-for-you). После этого ставьте обычные инженерные задачи:

> Добавь retry behavior при потере соединения.

## Команды, которые выполняет агент

```bash
pipx install embraion

cd MyProject
embraion update --check   # устаревший launcher обновить до init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # или copilot, claude-code
```

Затем агент настраивает проект по установленному `project-bootstrap/SKILL.md`.

## Что вы получаете

1. **Знания проекта**: важные архитектурные документы и источники истины.
2. **Policy проекта**: canonical, protected, generated и external paths.
3. **Validation**: реальные команды, которые доказывают, что изменение работает.
4. **Host projections**: сгенерированные файлы, которые доставляют эти инструкции в Codex, Copilot или Claude Code. Это не второй источник истины.
5. **Опциональный routing**: по умолчанию модель по-прежнему выбирает хост.
6. **Опциональный enforcement**: проверки protected paths, validation и review перед merge.

## Минимальная полезная настройка

Для большинства репозиториев сначала достаточно трёх вещей:

| Что | Файл |
| --- | --- |
| Что AI должен знать? | `.embraion/knowledge.yaml` |
| Какие правила он должен соблюдать? | `.embraion/policy.yaml` |
| Чем доказать, что изменение работает? | `.embraion/validation.yaml` |

Всё остальное может оставаться на безопасных значениях по умолчанию, пока реально не понадобится.

## Дальше

[Попробуйте безопасно в песочнице](playground.md).
