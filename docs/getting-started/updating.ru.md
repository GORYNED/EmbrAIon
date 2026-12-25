# Безопасное обновление

Версий две: launcher на машине и релиз, который закрепил каждый проект. Обновление launcher не мигрирует проекты.

![Безопасное обновление](../assets/diagrams/en/11-safe-update.svg){ loading=lazy }

## Что попросить у агента

> Обнови EmbrAIon в этом проекте.

Агент обновит launcher, переведёт pin проекта, обновит файлы хоста, запустит проверки и исправит то, о чём они сообщат. Вам нужно разрешить обновление и открыть новую сессию AI-клиента. См. [что остаётся вам](installation.md#what-remains-for-you).

## Команды, которые выполняет агент

```bash
pipx upgrade embraion

cd MyProject
embraion update --check
embraion update
embraion framework install
embraion projection diff --host codex --destination .
embraion install --host codex --destination .
embraion doctor
embraion status
embraion check
```

`update --check` только читает: сравнивает launcher и pin с последним стабильным релизом и проверяет его wheel и SHA-256 digest (`--json` для скриптов).

В конце `embraion update` перечисляет команды `embraion install --host ...` для каждого установленного хоста, чьи файлы устарели; выполните каждую. `status`, `doctor` и `check` тоже сообщают об устаревших файлах хоста, в том числе после изменения защищённых путей.

## Что меняет update

`update` переводит проект на версию установленного launcher, поэтому для другого релиза сначала установите другой launcher. Команда меняет pin, добавляет недостающие совместимые значения по умолчанию и сохраняет значения проекта. Новую конфигурацию она проверяет до записи и при несовместимости ничего не меняет. Миграцию неполной структуры она не угадывает и файлы хоста сама не переписывает.

Проект может оставаться на старом релизе; см. [Runtime и разрешение версий](../reference/runtime-version-resolution.md). Что остаётся стабильным между версиями, описано в разделе [о совместимости](https://github.com/GORYNED/EmbrAIon/blob/main/SUPPORT.md#compatibility).
