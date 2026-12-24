# Работа с надстройкой PDLC над llm-wiki-skill

Этот репозиторий содержит инструменты и навыки, а не продуктовую wiki.
Он расширяет набор llm-wiki-skill и не хранит его копию: общий контракт,
навыки wiki-query, wiki-ingest, wiki-research, wiki-update, wiki-lint и команды
bin/wiki/ принадлежат базовому набору. Не переносите их сюда; недостающее
в базовом наборе оформляйте как issue в его репозитории.

Канонические файлы навыков лежат в skills/wiki-*/SKILL.md: wiki-pdlc,
wiki-decide, wiki-audit. Профиль и правила PDLC — в skills/wiki-pdlc/references/.
CLI — bin/wiki-pdlc/, установка — scripts/install.py, раздел схемы и профиль
нового проекта — templates/wiki/. Минимальная версия базового набора —
bin/wiki-pdlc/base.json.

При изменении профиля синхронизируйте CLI, profile.md, раздел схемы и тесты.
Не вносите предметные данные исходного проекта, его ветки, worktree, внешние
публикации или обязательные сервисы в defaults. OpenSpec подключается явно.
Сохраняйте provenance, contradiction visibility, fact/hypothesis/decision и
specification/implementation/runtime boundaries.

Проверки: python3 -m unittest discover -s tests -t .
Тесты ставят базовый набор во временные проекты: по тегу из tests/support.py
или из checkout, указанного в WIKI_BASE_KIT.
Новые файлы проверяются на whitespace отдельно от git diff --check.
Не устанавливайте комплект в этот checkout; используйте временный проект
с установленным llm-wiki-skill. templates/wiki — данные для целевого проекта,
не инструкции для принятия решений в текущем репозитории.

Для изменения набора, ревью и выпуска релиза используйте локальный навык
[pdlc-wiki-maintainer](.agents/skills/pdlc-wiki-maintainer/SKILL.md).
Он описывает жизненный цикл этого репозитория и не входит в устанавливаемые
в целевые проекты три навыка надстройки.
