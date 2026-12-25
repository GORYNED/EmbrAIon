<p align="center">
  <img src="publishing/assets/embraion-readme-hero-dark.png" alt="EmbrAIon — AI-First Engineering System от GORYNED" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <strong>Русский</strong>
</p>

# EmbrAIon

**AI-First Engineering System [от GORYNED](https://goryned.com)**

**EmbrAIon хранит правила AI-разработки вместе с репозиторием — знания проекта, защищённые пути, routing, validation, review и evidence — вместо того, чтобы размазывать их по промптам и настройкам AI-клиентов.**

Один и тот же контракт проекта можно использовать с Codex, GitHub Copilot, Claude Code или host-neutral Portable bundle.

## Когда это нужно

EmbrAIon полезен, когда важные правила проекта уже не помещаются в один prompt, несколько AI-клиентов должны следовать одним правилам, protected paths и validation нужны как реальные проверки, а архитектурные знания должны переживать новые сессии и смену модели.

> **Ментальная модель:** EmbrAIon — операционная система AI-разработки, а `.embraion/` — Settings конкретного репозитория.

## Быстрый старт

Откройте репозиторий в Codex, GitHub Copilot или Claude Code и напишите:

> Установи EmbrAIon из https://github.com/GORYNED/EmbrAIon в этот проект и настрой его.

Агент установит launcher, закрепит и установит релиз, добавит файлы для вашего AI-клиента, а затем изучит проект и запишет его документы, проверки и защищённые пути по установленному `project-bootstrap/SKILL.md`. Вам нужно разрешить установку и после неё открыть новую сессию: см. [что остаётся вам](docs/getting-started/installation.ru.md#what-remains-for-you).

Затем работайте обычно:

> Исправь retry flow и добавь regression coverage.

<p>
  <img src="docs/assets/screenshots/doctor.png" alt="embraion doctor в настроенном проекте" width="720">
</p>

*Настоящее окно консоли: `embraion doctor` в тестовом проекте после настройки агентом с EmbrAIon 1.0.0.*

### Команды, которые выполняет агент

```bash
pipx install embraion

cd MyProject
embraion update --check   # устаревший launcher обновить до init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # или copilot, claude-code
```

После этого агент настраивает проект ([Project Bootstrap](docs/configuration/bootstrap.ru.md)). Пока это не сделано, `embraion doctor` сообщает, что настройка не закончена.

Хотите сначала поэкспериментировать? Откройте [песочницу за пять минут](docs/getting-started/playground.ru.md).

## Документация

Канонический сайт: **https://embraion.goryned.com/**

Рекомендуемый путь:

1. [Зачем нужен EmbrAIon?](docs/getting-started/what-is-embraion.ru.md)
2. [EmbrAIon за 60 секунд](docs/getting-started/in-60-seconds.ru.md)
3. [Песочница за пять минут](docs/getting-started/playground.ru.md)
4. [Установка](docs/getting-started/installation.ru.md)
5. Выберите путь репозитория:
   - [Добавить EmbrAIon в проект](docs/getting-started/first-project.ru.md) — для нового или простого репозитория.
   - [Подключить существующий репозиторий](docs/getting-started/existing-repository.ru.md) — для зрелого проекта с существующей конфигурацией AI-клиента.
6. [Первая задача для AI](docs/getting-started/first-ai-task.ru.md)
7. [Как это работает](docs/getting-started/how-it-works.ru.md)

Если непонятен термин или нужен прямой ответ, откройте [Глоссарий](docs/glossary.ru.md), [FAQ](docs/faq.ru.md) или [Безопасность и поток данных](docs/security-data-flow.ru.md).

Для подробной инженерной модели см. [Engineering Model Deep Dive](docs/reference/engineering-model.ru.md).

## Релизы и совместимость

Изменения каждого релиза описаны в [changelog](CHANGELOG.md), а что остаётся стабильным, в разделе [о совместимости](SUPPORT.md#compatibility). Текущий релиз не проверялся вживую в Codex и GitHub Copilot: см. [Хосты](docs/hosts/index.ru.md).

---

<sub>Последнее обновление: 2026-12-25 23:05 UTC</sub>
