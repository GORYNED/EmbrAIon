# Решение проблем

Сначала попросите агента: команды ниже выполнит он.

## С чего начать

Напишите:

> Проверь настройку EmbrAIon в этом проекте и исправь то, что не так.

### Команды, которые выполняет агент

```bash
embraion doctor
embraion status
```

## Команда `embraion` не найдена

Напишите:

> Сделай команду `embraion` доступной в новых сессиях.

Launcher не попал в `PATH`, часто после установки в виртуальное окружение. После исправления откройте новую сессию.

### Команды, которые выполняет агент

```bash
embraion --version
pipx ensurepath
```

## `Invalid .embraion/...`

Напишите:

> Исправь неверную конфигурацию EmbrAIon.

`embraion doctor` сообщает о сломанном файле `.embraion` как об ошибке и завершается с кодом 1. Частые причины: строка вместо списка, нет обязательного поля, неподдерживаемый класс данных или уровень доступа, настройка не в том файле. Исправляется [канонический файл](../configuration/project-files.md), а не сгенерированные файлы хоста.

### Команды, которые выполняет агент

```bash
embraion doctor
embraion validate
```

## `Projection conflicts with user-modified or unowned files`

Напишите:

> Покажи конфликты файлов EmbrAIon и установи только то, что не заменяет наши файлы.

`--force` агент применяет только после вашего решения заменить файл.

### Команды, которые выполняет агент

```bash
embraion projection diff --host codex --destination .
embraion projection diff --host codex --destination . --component skills
embraion install --host codex --destination . --component skills
```

## Файлы хоста устарели

Напишите:

> Обнови файлы EmbrAIon для нашего AI-клиента.

`update` не переписывает файлы хоста, а перечисляет нужные команды `install`. `status`, `doctor` и `check` сообщают об устаревших файлах, в том числе после изменения защищённых путей. После обновления откройте новую сессию.

### Команды, которые выполняет агент

```bash
embraion status             # называет устаревшие хосты и команду для каждого
embraion install ...        # выполнить команду, которую напечатал status
```

## Версии launcher и проекта различаются

Напишите:

> Переведи проект на текущий релиз EmbrAIon.

Обычные команды запускают закреплённый релиз из кэша, поэтому различие не мешает, пока вы не захотите [обновиться](../getting-started/updating.md).

### Команды, которые выполняет агент

```bash
pipx upgrade embraion   # для установки через pipx; нужную команду называет `embraion update --check`
cd MyProject
embraion update
```

## `Validation ... skipped` или `NOT RUN  validation`

Напишите:

> Запиши наши настоящие команды тестов и включи их в проверку EmbrAIon.

`skipped` значит, что в профиле нет команд. `NOT RUN  validation` значит, что `check` не запускает тесты проекта; перечислите профили в `check.validation-profiles` файла `.embraion/policy.yaml`.

### Команды, которые выполняет агент

```bash
embraion validation list
embraion validation run affected
embraion check
```

## Проверка не прошла

Напишите:

> Запусти упавшую проверку, найди причину и исправь её.

Агент исправляет проект и не ослабляет policy ради зелёного результата.

### Команды, которые выполняет агент

```bash
embraion validation run affected
```

## `Unknown validation profile`

Напишите:

> Исправь имя профиля проверки.

Запрошен профиль, которого нет в `.embraion/validation.yaml`.

## Enforcement выключен

Напишите:

> Добавь проверку EmbrAIon в CI.

По умолчанию он выключен. Чтобы проверка блокировала merge, сделайте её обязательной в настройках репозитория на GitHub. См. [Enforcement](enforcement.md).

### Команды, которые выполняет агент

```bash
embraion enforcement status
```

## Изменён защищённый путь

Напишите:

> Проверь, менялись ли защищённые файлы.

Файлы хоста это инструкции, а не sandbox; изменение обнаруживают validation и enforcement. Без remote `check --local` в основной ветке видит только незакоммиченные изменения и сообщает об этом; для более ранних коммитов добавляется `--base-ref`.

### Команды, которые выполняет агент

```bash
embraion enforcement status
embraion enforcement check --local
embraion enforcement check --base-ref origin/main
embraion enforcement check --local --base-ref <commit>
```

## Неожиданный `host-default` или модель не переключилась

Напишите:

> Покажи, какой routing получается для этой задачи.

`host-default` это норма: модель выбирает сам AI-клиент. `.embraion/routing.yaml` не управляет выбором модели в интерфейсе клиента. `embraion execute` это [отдельный путь](../configuration/execution.md).

### Команды, которые выполняет агент

```bash
embraion route --host codex --route-class substantial --data PRIVATE
```

## Кэш runtime занимает место

Напишите:

> Покажи старые runtime EmbrAIon и удали ненужные.

Перед `--apply` агент покажет пробный запуск.

### Команды, которые выполняет агент

```bash
embraion cache list
embraion cache prune --older-than 90
embraion cache prune --older-than 90 --apply
```

## Не помогло?

См. [Поддержку](../oss/support.md) или попросите агента подготовить GitHub Issue с версией EmbrAIon, операционной системой, командой, текстом ошибки и минимальным примером, без секретов и приватных данных проекта.
