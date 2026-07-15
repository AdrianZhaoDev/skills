# Codex Skills

[简体中文](cn/README.md)

A collection of practical skills for Codex. Each skill is self-contained and can be copied into a Codex skills directory.

## Catalog

| Skill | Description |
| --- | --- |
| [export-codex-chat](skills/export-codex-chat/README.md) | Export the current Codex thread to a clean UTF-8 Markdown transcript. |

## Install a Skill

Clone this repository, then copy the desired skill directory into your Codex skills directory:

```powershell
git clone git@github.com:AdrianZhaoDev/skills.git
Copy-Item -Recurse .\skills\export-codex-chat "$CODEX_HOME\skills\export-codex-chat"
```

Codex loads the English `SKILL.md` as the active skill definition. Chinese documentation is available under [`cn/`](cn/).

## License

This repository is available under the [MIT License](LICENSE).
