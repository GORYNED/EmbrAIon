# Установка

EmbrAIon использует один глобальный launcher на машине. Каждый проект фиксирует точную версию framework, которую ожидает.

!!! tip "Простыми словами"
    Команда `embraion` устанавливается один раз. Каждый репозиторий хранит собственный version pin, поэтому одна машина может работать с проектами на разных версиях EmbrAIon.

## Требования

- Windows, macOS или Linux
- Python 3.11 или новее
- `pipx` для рекомендуемой изолированной установки CLI
- Git в вашем `PATH`

### Git и GitHub

Git — заявленное предварительное требование EmbrAIon. Проверки проекта, worktree и записи решений читают и меняют состояние Git. Командам worktree нужен Git 2.36 или новее, потому что они читают `git worktree list --porcelain -z`. CLI не проверяет версию Git за вас.

GitHub — поддерживаемая платформа хостинга и поставки. GitHub CLI `gh` с выполненным входом нужен только когда `embraion worktree gc` проверяет влитые pull request. Без него очистка сохраняет ресурсы, которые не может доказать.

Универсальные правила остаются в workflow [worktree](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/worktree.md) и [delivery](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/delivery.md). Их механика Git и GitHub описана в [одном месте](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/git.md). Решение записано в [ADR 0001](../architecture/decisions/0001-git-is-a-prerequisite-git-mechanics-live-in-one-place.md).

## Что попросить у агента

Откройте проект в своём AI-клиенте и напишите:

> Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его.

Агент проверит Python, Git и репозиторий, установит launcher, закрепит релиз, установит файлы для вашего AI-клиента и настроит проект: запишет его документы, проверки и защищённые пути по установленному `project-bootstrap/SKILL.md` (`.claude/skills/` для Claude Code, `.agents/skills/` для Codex, `.github/skills/` для Copilot). Просьба «настрой EmbrAIon» включает и установку, и настройку. Пока не сделано и то и другое, `embraion doctor` сообщает, что настройка не закончена. Если хост ещё не загрузил skill, агент сначала читает официальные инструкции по установке.

## Что остаётся вам {#what-remains-for-you}

- разрешить установку launcher;
- открыть новую сессию AI-клиента: новые правила он загружает при её старте;
- подтверждать изменения защищённых файлов, когда клиент спросит;
- если хотите сделать проверку обязательной, включить это в настройках репозитория на GitHub.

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

Затем агент настраивает проект ([Project Bootstrap](../configuration/bootstrap.md)).

Порядок важен: старый launcher, выполнивший `init` первым, настроит проект по-старому. Если `update --check` сообщает, что launcher устарел, агент обновляет его до `init` ([какой командой](updating.ru.md#upgrade-the-launcher-that-runs)). Если проверка релиза или runtime не прошла, настройка не закончена, и агент сообщает об этом.

Если `pipx` нет, установите launcher в виртуальное окружение (`python -m venv`, затем `pip install embraion`) и добавьте `embraion` в `PATH`, чтобы следующие сессии его находили.

Проверка launcher:

```bash
embraion --version
embraion help
```

## Один launcher, разные версии проектов

Установка launcher не меняет ни один репозиторий. Каждый проект записывает свою версию в `.embraion/project.yaml`. Если она отличается от версии launcher, EmbrAIon запускает именно этот опубликованный релиз из `~/.embraion/versions/<version>/`.

## Особенности платформ

- **Windows:** после `pipx ensurepath` заново откройте PowerShell, чтобы обновился `PATH`.
- **macOS:** удобно ставить `pipx` через Homebrew.
- **Linux:** установите Python 3.11+ и `pipx` из пакетов своего дистрибутива.

## Дальше

- Хотите попробовать без риска? [Откройте песочницу](playground.md).
- Готовы подключить репозиторий? [Добавьте EmbrAIon в проект](first-project.md).
