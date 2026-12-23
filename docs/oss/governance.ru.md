# Governance

EmbrAIon поддерживается GORYNED.

Текущая модель намеренно простая:

- GORYNED — upstream maintainer и final decision-maker;
- каждое изменение попадает в `main` через Pull Request, в том числе изменения самого maintainer;
- проверка `ci passed` является evidence gate;
- accepted Pull Requests используют Squash merge;
- опубликованные `vX.Y.Z` release tags должны оставаться immutable.

Каноническая policy: [GOVERNANCE.md](https://github.com/GORYNED/EmbrAIon/blob/main/GOVERNANCE.md).
