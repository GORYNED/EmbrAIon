# Добавить EmbrAIon в проект

## Что попросить у агента

Откройте репозиторий или пустую папку в своём AI-клиенте и напишите:

> Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его.

Агент инициализирует проект, закрепит релиз, установит файлы для вашего клиента, а затем настроит проект по установленному `project-bootstrap/SKILL.md`. Он привяжет существующие документы, сохранит имеющиеся настройки, запишет реальные проверки и сообщит, что пропустил или не смог решить. Писать YAML вам не нужно. См. [что остаётся вам](installation.md#what-remains-for-you).

Если в репозитории уже есть своя конфигурация AI-клиента, откройте [Подключение существующего репозитория](existing-repository.md).

## Команды, которые выполняет агент

```bash
pipx install embraion

cd MyProject
embraion update --check   # устаревший launcher обновить до init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # или copilot, claude-code
embraion status
embraion doctor
```

`init` записывает только pin версии. `update` записывает официальный wheel и его SHA-256 digest, а `framework install` проверяет его и готовит runtime проекта. Если любой из этих шагов не прошёл, настройка не закончена.

Устанавливайте только нужные клиенты; `portable` это bundle, не привязанный к хосту:

```bash
embraion install --host codex --destination .
embraion install --host copilot --destination .
embraion install --host claude-code --destination .
embraion install --host portable --destination vendor/embraion
```

Когда агент записал реальные проверки:

```bash
embraion validate --strict
embraion check
```

`check` печатает `NOT RUN  validation`, если тесты проекта в него не входят; чтобы включить их, перечислите профили в `check.validation-profiles` файла `.embraion/policy.yaml`. Эти команды проверяют файлы; что клиент их загрузил, подтверждает только новая сессия.

## Что создаётся

```text
.embraion/
├── .gitignore
├── project.yaml
├── knowledge.yaml
├── policy.yaml
├── deployments.yaml
├── routing.yaml
├── validation.yaml
└── agents.yaml
```

| Файл | Что хранит |
| --- | --- |
| `project.yaml` | identity проекта, pin версии, метаданные возможностей |
| `knowledge.yaml` | ссылки на знания проекта |
| `policy.yaml` | классы источников, privacy, review и enforcement |
| `deployments.yaml` | выбранные проектом модели и провайдеры |
| `routing.yaml` | необязательные настройки модели, effort и опций по хостам |
| `validation.yaml` | команды проверок |
| `agents.yaml` | агенты проекта; `[]` сохраняет роли Core |

`.embraion/state/` и `.embraion/cache/` остаются локальными.

## Дальше

- [Настройка EmbrAIon](../configuration/index.md)
- [Первая задача для AI](first-ai-task.md)
