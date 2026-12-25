# Подключить существующий репозиторий

EmbrAIon можно добавить в зрелый репозиторий, не забирая себе файлы, которыми уже управляет проект или AI-клиент.

## Что попросить у агента

> Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его. Сохрани нашу конфигурацию AI-клиента и покажи конфликты до замены файлов.

Агент изучит `.embraion/**` и файлы хоста, покажет, что изменится, установит только согласованные компоненты и настроит проект по существующим документам, policy и CI ([Project Bootstrap](../configuration/bootstrap.md)). Он спросит вас, что делать с каждым конфликтом, и не заменит файл без вашего согласия. См. также [что остаётся вам](installation.md#what-remains-for-you).

## Команды, которые выполняет агент

### 1. Инициализация

```bash
pipx install embraion

cd MyProject
embraion update --check   # устаревший launcher обновить до init
embraion init
embraion update
embraion framework install
embraion doctor
```

`init` создаёт `.embraion/` и правила ignore для локальных state и cache. Hooks и enforcement не устанавливаются. Если проект уже инициализирован, его конфигурация сохраняется.

### 2. Подготовка к настройке

После установки skills (шаг 3) агент настраивает проект по установленному `project-bootstrap/SKILL.md`.

### 3. Сначала просмотрите host adoption

Если в репозитории уже есть Codex/Copilot/Claude configuration, не перезаписывайте её сразу.

Посмотрите projection:

```bash
embraion projection diff --host codex --destination .
```

Для selective adoption начните с reusable skills:

```bash
embraion projection diff   --host codex   --destination .   --component skills
```

Затем установите только этот component:

```bash
embraion install   --host codex   --destination .   --component skills
```

Повторяйте `--component` только когда осознанно хотите передать EmbrAIon ownership дополнительных components.

Если зрелый Codex-репозиторий уже владеет `.codex/config.toml`, используйте partial config ownership вместо замены файла:

```bash
embraion projection diff   --host codex   --component config   --config-mode merge

embraion install   --host codex   --component config   --config-mode merge
```

Так project-owned Codex settings сохраняются, а EmbrAIon управляет только необходимыми ключами `[agents]` и своим отмеченным блоком внутри `developer_instructions`.

### 4. Разрешайте конфликты осознанно

EmbrAIon отличает сгенерированные файлы, которые можно безопасно обновить, от user-owned или локально изменённых.

Projection ownership state в `.embraion/state/` локален и gitignored. Если framework update запускается в свежем worktree без локального projection ledger, EmbrAIon пробует консервативно восстановить ownership из точного предыдущего project pin. Файл считается восстановленным только если текущие bytes точно совпадают с projection предыдущей опубликованной версии EmbrAIon.

Если предыдущий runtime не удаётся разрешить, destination отличается или файл был изменён, EmbrAIon не угадывает ownership и продолжает сообщать conflict. Recovery никогда не работает как `--force`.

Если `projection diff` показывает конфликт:

1. изучите конфликтующий файл;
2. решите, какая система должна им владеть;
3. предпочитайте selective installation, если нужны только некоторые components;
4. используйте `--force` только при явно намеренной замене.

### 5. Проверьте контракт проекта

```bash
embraion doctor
embraion status
embraion context slots
embraion policy show
embraion validation list
```

Если validation profiles содержат реальные команды, запустите подходящий профиль. Structured profiles могут объявлять runtime parameters для base ref, head ref, filter или justification:

```bash
embraion validation run affected --param base-ref=origin/main
```

После установки host projections добавьте strict parity gate:

```bash
embraion projection verify --host codex --component agents --component skills
embraion projection verify --host copilot
```

Чистая проверка завершается с кодом 0. Любой create/update/conflict/obsolete drift даёт non-zero, поэтому команда подходит для CI.

### 6. Enforcement добавляйте последним

Не начинайте adoption с merge enforcement. Сначала сделайте project policy и validation надёжными.

Когда они готовы, enforcement можно установить явно:

```bash
embraion enforcement install   --surface github-actions   --validation-profile affected
```

Перед тем как делать status check обязательным, прочитайте [Enforcement](../guides/enforcement.md).

## Рекомендуемый порядок подключения

![Подключение существующего репозитория](../assets/diagrams/en/03-adopt-existing-repository.svg){ loading=lazy }

## Дальше

[Настройте проект](../configuration/index.md) или [запустите первую AI-задачу](first-ai-task.md).
