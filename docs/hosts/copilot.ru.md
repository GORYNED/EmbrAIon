# GitHub Copilot

!!! note
    Текущий релиз не проверялся вживую в Codex и GitHub Copilot. Предыдущие версии в них работали, потому что изначально EmbrAIon разрабатывался именно в них. Сгенерированные файлы покрыты автоматическими тестами.

## Project Bootstrap

Проецируемый канонический Core skill `project-bootstrap` поддерживает «Настрой EmbrAIon для этого проекта». Установите component `skills` и используйте его в активной сессии; trust, permissions и загрузка skills определяются хостом. Lead изучает истину репозитория, сохраняет настройки, находит реальную validation и оставляет routing необязательным. См. [Project Bootstrap](../configuration/bootstrap.md).

## Что это

GitHub Copilot adapter проецирует EmbrAIon Core/project agents и reusable skills в repository-native locations Copilot.

## Установка

```bash
embraion install --host copilot --destination .
```

## Generated structure

```text
.github/
├── agents/
│   ├── analyst.agent.md
│   ├── architect.agent.md
│   ├── reviewer.agent.md
│   └── ...
├── instructions/
│   └── embraion-core.instructions.md
└── skills/
    ├── implementation/
    ├── orchestration/
    ├── project-bootstrap/
    ├── review/
    ├── routing-configuration/
    └── ...
```

Generated files — projections. Project policy, knowledge, validation, agents и optional routing overrides остаются canonical в `.embraion/`.

## Delivery semantics

Generated Copilot agent profiles включают repository instructions через `include-custom-instructions: true`. Это важно, когда Copilot вызывает profile как custom subagent: repository instruction files не наследуются custom subagents по умолчанию.

Host всё ещё может глобально отключить repository instructions, а host-level settings имеют приоритет над projection.

Generated `tools` — allowlist инструментов, доступных на активной Copilot surface. EmbrAIon может запрашивать aliases `read`, `search`, `edit`, `execute`, но не обещает, что host реально предоставляет каждый alias в каждом custom-subagent context.

Компонент `skills` также записывает `.github/instructions/embraion-core.instructions.md` с `applyTo: "**"`: правила Core, которые действуют в каждой задаче, предлагаются как path-specific repository instruction file для всех путей. Правила, нужные только в некоторых задачах, перечислены там с условием, а их текст лежит в `references/rules/` skill `orchestration`. Применяет ли такие файлы конкретный режим (чат в IDE, CLI, coding agent или code review), зависит от режима и его настроек; это нужно проверить в нём самом.

Skills в `.github/skills/` проецируются как root/session procedural capabilities. Adapter не обещает автоматическое inheritance этих skills каждым custom subagent, пока GitHub не предоставляет такой contract и EmbrAIon явно его не конфигурирует.

В зависимости от surface Copilot может читать skills также из `.claude/skills/` и `.agents/skills/`, а VS Code может читать агентов из `.claude/agents/`. Поэтому в проекте с несколькими хостами EmbrAIon один и тот же skill или роль может появиться несколько раз.

## Routing

Применяйте [канонический assignment routing contract](https://github.com/GORYNED/EmbrAIon/blob/main/core/skills/orchestration/references/delegation.md) перед каждым новым или повторно используемым заданием. Core определяет classification, resolution, reuse, evidence и cross-host handoff со свежими privacy/access checks; [native adapter](https://github.com/GORYNED/EmbrAIon/blob/main/adapters/copilot/orchestration.md) определяет механизмы конкретного host. Concrete deployment choices принадлежат `.embraion/`; generated specialist profiles остаются model-neutral.

CLI поддерживает definition `model`, ordered `models`, `modelPolicy` и `reasoningEffort`, а также per-call settings, если они есть в установленной схеме `task`/`session.startSubagent`. Precedence: call, `settings.subagents`, definition, parent; `models` имеет приоритет над `model`. Обязательная model требует поддерживаемой policy `required`; `preferred` и Auto могут наследовать parent. VS Code поддерживает per-call model и definition model string/array, но может отклонить более дорогой tier, чем у parent. VS Code описывает `reasoning-effort` и `model-policy` в файлах агентов, но для них всё равно нужно подтверждение installed version/schema; CLI field names не взаимозаменяемы. Local harness в VS Code устарел, его планируют удалить в феврале 2027 года. Для cloud/general agents подтверждена `model`, но не CLI-only controls.

Обязательные settings нельзя молча заменить, ограничить cap или унаследовать. Неизвестная surface, schema или options — capability limitation, требующая разрешения по Core. Документация проверена 2026-12-23; ссылки на официальные источники находятся в native adapter. Проверяйте installed schema, precedence и effective settings при invocation. Подготовка маршрута ещё не означает execution.

```bash
embraion route --host copilot --route-class substantial --data PRIVATE
```

Opt-in planner `embraion dispatch --native-surface` поддерживает `copilot-cli`, `copilot-vscode`, or `copilot-cloud`; `--task-class` выбирает настроенный assignment route. `native-plan` содержит `status`, `arguments`, `definition-overrides`, `requirements`, `limitations` и `executed: false`. `prepared` означает static translation; `handoff-required` требует native loading/session step, а `capability-limitation` блокирует invocation до разрешения проблемы. Проверка active schema, effective configuration и eligibility всё ещё необходима.

## Selective adoption

Copilot поддерживает `agents` и `skills` components:

```bash
embraion install --host copilot --destination . --component skills
embraion install --host copilot --destination . --component agents --component skills
```

Preview:

```bash
embraion projection diff --host copilot --destination .
```

## Verify

```bash
embraion doctor
embraion status
```

Перед reinstall в репозиторий, уже владеющий `.github/` AI configuration, используйте `embraion projection diff --host copilot --destination .`.

## Дальнейшая настройка

См. [Разговорную настройку](../configuration/ai-hosts.md) и [Подключение существующего репозитория](../getting-started/existing-repository.md).
