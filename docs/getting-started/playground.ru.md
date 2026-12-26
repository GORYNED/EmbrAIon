# Песочница за пять минут

Попробуйте EmbrAIon в новом пустом репозитории, не трогая существующий код.

## Что попросить у агента

> Создай новый Git-репозиторий в папке embraion-playground, установи туда EmbrAIon из https://github.com/GORYNED/EmbrAIon и настрой его.

Агент создаст папку, установит EmbrAIon, настроит проект и покажет результат в `.embraion/`. Вам нужно разрешить установку launcher и открыть новую папку в новой сессии.

## Что вы должны увидеть

В пустом репозитории нет тестов, поэтому профили проверок остаются пустыми и дают `skipped`, а не ложный успех. Без overrides routing даёт `host-default`: модель по-прежнему выбирает хост. Агент не должен придумывать проверки ([Project Bootstrap](../configuration/bootstrap.md)).

```text
init
 ↓
project-owned .embraion/ contract
 ↓
host projection
 ↓
normal AI conversation
 ↓
routing / validation / policy inspection
```

Песочница не имитирует платные вызовы провайдеров и тесты приложения.

## Команды, которые выполняет агент

```bash
mkdir embraion-playground
cd embraion-playground
git init

pipx install embraion
embraion update --check   # устаревший launcher обновить до init
embraion init --name EmbrAIonPlayground
embraion update
embraion framework install
embraion install --host codex --destination .   # или copilot, claude-code

embraion doctor
embraion status
embraion policy show
embraion validation list
embraion route --host codex --route-class substantial --data PRIVATE
```

Затем агент настраивает проект по установленному `project-bootstrap/SKILL.md`. Локальные `.embraion/state/` и `.embraion/cache/` не попадают в Git.

## Дальше

Посмотрите примеры [Minimal](../examples/minimal.md), [Python](../examples/python.md) и [Unity](../examples/unity.md), затем [добавьте EmbrAIon в проект](first-project.md) или [подключите существующий репозиторий](existing-repository.md).

Чтобы убрать за собой, попросите агента удалить папку `embraion-playground`.
