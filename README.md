<p align="center">
  <img src="publishing/assets/embraion-readme-hero-dark.png" alt="EmbrAIon — AI-First Engineering System by GORYNED" width="100%">
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="README.ru.md">Русский</a>
</p>

# EmbrAIon

**AI-First Engineering System [by GORYNED](https://goryned.com)**

**EmbrAIon keeps the rules for AI-assisted engineering with the repository — project knowledge, protected paths, routing, validation, review, and evidence — instead of scattering them across prompts and AI-client settings.**

Use the same project contract with Codex, GitHub Copilot, Claude Code, or a host-neutral Portable bundle.

## Why use it?

Use EmbrAIon when:

- important project rules no longer fit in one prompt;
- several AI clients need to follow the same repository contract;
- protected paths and validation need deterministic checks rather than prose alone;
- architecture knowledge and policy must survive model/session changes;
- model selection, review, and evidence should be reusable project settings instead of ad hoc choices.

> **Mental model:** EmbrAIon is the operating system for AI-assisted engineering; `.embraion/` is the Settings for this repository.

EmbrAIon does **not** replace the AI client, intercept every prompt, or run inside the finished product.

## Quick start

Open your repository in Codex, GitHub Copilot or Claude Code and ask:

> Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.

The agent installs the launcher, pins and installs the release, adds the files for your AI client, then studies the project and records its documents, checks and protected paths, following the installed `project-bootstrap/SKILL.md`. You allow the installation and open a new session afterwards: see [what remains for you](docs/getting-started/installation.md#what-remains-for-you).

Then work normally:

> Fix the retry flow and add regression coverage.

<p>
  <img src="docs/assets/screenshots/doctor.png" alt="embraion doctor in a set up project" width="720">
</p>

*A real console window: `embraion doctor` in a test project after the agent set it up with EmbrAIon 1.0.0.*

### Commands the agent runs

```bash
pipx install embraion

cd MyProject
embraion update --check   # upgrade an outdated launcher before init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # or copilot, claude-code
```

Then the agent configures the project ([Project Bootstrap](docs/configuration/bootstrap.md)). Until that is done, `embraion doctor` reports the setup as not finished.

Want to experiment first? Use the [Five-Minute Sandbox](docs/getting-started/playground.md).

## Before / after

```text
Before
prompts + AGENTS.md + host settings + CI + tribal knowledge
                         ↓
                      drift

After
                 .embraion/
                     ↓
      one repository-owned project contract
                     ↓
      host projections + validation + review
```

## Documentation

Canonical site: **https://embraion.goryned.com/**

Recommended onboarding:

1. [Why EmbrAIon?](docs/getting-started/what-is-embraion.md)
2. [EmbrAIon in 60 Seconds](docs/getting-started/in-60-seconds.md)
3. [Five-Minute Sandbox](docs/getting-started/playground.md)
4. [Installation](docs/getting-started/installation.md)
5. Choose the repository path:
   - [Add EmbrAIon to a Project](docs/getting-started/first-project.md) for a new or simple repository.
   - [Adopt an Existing Repository](docs/getting-started/existing-repository.md) for a mature repository with existing AI-client configuration.
6. [Your First AI Task](docs/getting-started/first-ai-task.md)
7. [How It Works](docs/getting-started/how-it-works.md)

Need a term or a direct answer? See the [Glossary](docs/glossary.md), [FAQ](docs/faq.md), and [Security & Data Flow](docs/security-data-flow.md).

For engineers, see [Engineering Model Deep Dive](docs/reference/engineering-model.md).

## Releases and compatibility

See the [changelog](CHANGELOG.md) for what each release changed and [compatibility](SUPPORT.md#compatibility) for what stays stable. The current release was not checked live in Codex and GitHub Copilot; see [Host integrations](docs/hosts/index.md).

## Examples

- [Minimal](examples/minimal/) — smallest complete project overlay.
- [Python](examples/python/) — ordinary Python app + EmbrAIon engineering layer.
- [Unity](examples/unity/) — Unity 6 project with EmbrAIon outside the game runtime.

## License and brand

Source code and documentation are licensed under the [MIT License](LICENSE) except where explicitly stated otherwise. The **EmbrAIon** and **GORYNED** names, logos, wordmarks, visual marks, and files under `publishing/assets/` are governed separately by [TRADEMARKS.md](TRADEMARKS.md).

---

<sub>Last updated: 2026-12-25 23:05 UTC</sub>
