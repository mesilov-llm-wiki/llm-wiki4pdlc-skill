# Changelog

## Unreleased

## 0.2.0 - 2026-12-24

### Changed

- **Несовместимое изменение.** Набор стал надстройкой над
  [llm-wiki-skill](https://github.com/mesilov-llm-wiki/llm-wiki-skill) и больше
  не содержит его копии. Базовый набор версии 0.4.3 или новее ставится
  в проект первым; надстройка добавляет три навыка — `wiki-pdlc`, `wiki-decide`,
  `wiki-audit` — и команды `bin/wiki-pdlc/{doctor,lint,status,trace,update}`.
  Навыки `wiki-query`, `wiki-ingest`, `wiki-research`, `wiki-update`, `wiki-lint`,
  общий контракт, глоссарий, правила письма, raw, метаданные OKF и команды
  `bin/wiki/*` приходят из базового набора вместе с его наработками до 0.4.3:
  режим OKF 0.3, `okf-lint`, `okf-scan`, `meta-lint`, `migrate`, порядок чтения.
  Новый навык `wiki-pdlc` описывает, чем правила PDLC дополняют каждую базовую
  процедуру: слои, линзы, метастраницы, решения и трассировку.
  Метастраница, которая ссылается на источники из `raw/`, перечисляет их
  в `sources`.
  ([#30](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/30), [#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

- Установщик требует базовый набор и останавливается до записи, если его нет,
  он старее 0.4.3, его manifest относится к другому репозиторию или в проекте
  стоит комплект 0.1.0. Он копирует только файлы надстройки, ведёт отдельный
  manifest `wiki-pdlc-version.json` и не меняет файлы базового набора.
  `--init-wiki` добавляет раздел «Расширение PDLC» в существующую
  `knowledge/SCHEMA.md` и `wiki.config.json`, если профиля ещё нет;
  начальный корпус создаёт базовый набор.
  Слои и метастраницы появляются с первым содержимым, пустые заготовки не
  создаются. Выбор агента убран: ссылки `.claude/skills/` повторяют выбор,
  сделанный при установке базового набора. ([#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

- `bin/wiki-pdlc/update` обновляет только надстройку и отклоняет до записи
  revision, которой нужен более новый базовый набор. `bin/wiki-pdlc/doctor`
  дополнительно проверяет базовый набор и его версию (`base.kit`) и раздел
  схемы (`schema.extension`). `bin/wiki-pdlc/lint` и `status` проверяют и
  считают только решения, домены, представления и карты трассировки;
  ссылки, глоссарий, журнал, raw и метаданные проверяют команды `bin/wiki/*`.
  ([#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

- Профиль `wiki.config.json` содержит только поля надстройки: `corpus_root`,
  `openspec_root`, `layers`, `documents` (`synthesis`, `assumptions`,
  `open_questions`), `views`, `decision_name_pattern`, `decision_statuses`.
  Корпус — каталог с соседними `raw/` и `knowledge/`. ([#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

### Removed

- **Несовместимое изменение.** Навык `wiki-merge`: объединение и разделение
  страниц выполняет `wiki-update` базового набора, правила PDLC для них
  перенесены в `wiki-pdlc`. ([#30](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/30), [#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

- **Несовместимое изменение.** Собственные копии `bin/wiki/*`, `scripts/update.py`,
  общего контракта, `utr-source` и начального корпуса `templates/wiki/{raw,knowledge}`.
  Вместе с ними удалены: дерево `raw/<категория>/<тема>/…` и поле `raw_categories`
  (раскладку `raw/sources/YYYY-MM-DD-slug/` и `raw/research/YYYY-MM-DD-slug/`
  задаёт базовый набор), собственная проверка формы OKF v0.2, `lint --fix`
  с сортировкой глоссария, проверка обновлений в начале сессии, меню выбора
  агента и флаги `--agent`, `--claude`. ([#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

- **Несовместимое изменение.** Поля профиля `raw_root`, `knowledge_root`,
  `raw_categories`, `scan_files`, `glossary_sort`, `project_name`, `context`,
  `language` и ключи `documents.{schema,index,glossary,log}`. Каждое удалённое
  поле даёт ошибку, которая называет замену; молчаливой подстановки нет.
  ([#31](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/31)).

### Added

- `scripts/migrate.py` готовит проект с комплектом 0.1.0 к установке надстройки.
  Без `--write` показывает план; с `--write` удаляет неизменённые файлы прежнего
  комплекта по его manifest, сохраняет изменённые файлы, manifest и профиль
  в `.wiki-kit-backups/<id>/`, удаляет ссылки `.claude/skills/` на прежние
  навыки и переводит `wiki.config.json` на новые поля. `raw/` и `knowledge/`
  не меняются: команда только сообщает единицы raw в папках тем и строки
  схемы с прежней раскладкой. Профиль с раздельными `raw_root` и
  `knowledge_root` не переводится автоматически. ([#32](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/32)).

- [Руководство по переходу с 0.1.0](docs/migration-0.2.0.md): снятие прежнего
  комплекта, профиль, установка базового набора и надстройки, схема, раскладка
  raw, режим OKF 0.3, проверка и откат. Порядок проверен тестом на комплекте
  из тега `0.1.0`. ([#32](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/32)).

### Migration

- Установка поверх комплекта 0.1.0 отклоняется. Порядок перехода:
  `scripts/migrate.py --write`, установка llm-wiki-skill, установка надстройки
  с `--init-wiki`, правка схемы, перенос единиц raw, `bin/wiki/migrate --raw --write`,
  проверки. Существующий профиль установщик надстройки сохраняет.
  Команда `bin/wiki/update` из 0.1.0 перейти на 0.2.0 не может: она
  останавливается до записи с ошибкой `Неполный комплект:
  skills/wiki-ingest/SKILL.md`. ([#32](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/32)).

- Единицы raw из папок тем переносит в `raw/sources/` и `raw/research/`
  команда базового набора `bin/wiki/migrate --raw-layout`. Она умеет это
  с версии 0.4.3
  ([llm-wiki-skill#86](https://github.com/mesilov-llm-wiki/llm-wiki-skill/issues/86)),
  поэтому минимальная версия базового набора — 0.4.3.
  Единицам `raw/sources/` нужно поле `x-llmwiki-retrieved`.
  Общая точка расширения в контракте базового набора —
  [llm-wiki-skill#85](https://github.com/mesilov-llm-wiki/llm-wiki-skill/issues/85);
  до её появления правила надстройки подключаются разделом схемы.

## 0.1.0 - 2026-10-09

### Added

- `bin/wiki/doctor` проверяет Git remote целевого проекта и запуск `gh` или
  `glab`. Явные `--forge-network` и `--require-forge` проверяют авторизацию
  на нужном хосте и чтение репозитория, issue и PR/MR; `--forge-remote` и
  `--forge-provider` позволяют выбрать remote и корпоративный provider.
  Отчёт отделяет чтение и заявленные API права от непроверенной записи,
  не раскрывает сырой вывод клиентов. По умолчанию сеть выключена;
  forge остаётся необязательным для локальной wiki.
  ([#12](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/12)).

- Дефолтные категории raw `sources` и `research` с пояснениями назначения
  и деревом по теме и датированной единице. Новые единицы получают обязательный
  корневой README.md с YAML frontmatter по форме OKF v0.2; оригиналы сохраняют
  свои форматы. Явный список категорий заменяет defaults, включая `[]`.
  Существующая schema и структура сохраняются без автоматической миграции;
  содержание и полноту оснований проверяет агент.
  [#18](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/18).

- Детерминированный `bin/wiki/raw-lint` для корневых README.md единиц raw:
  настоящий YAML, форма OKF v0.2, дерево и минимальный локальный контракт,
  ID источников, метаданные, даты с UTC offset и локальные адреса.
  Поддерживает явный scope, JSON, коды 0/1/2 и `--okf-only` для собственной схемы;
  ничего не записывает, не открывает внешние URL и не исполняет ресурсы.
  Команде нужен явно установленный PyYAML 6.0.3; прочие CLI сохраняют stdlib.
  Шесть навыков создания, изменения и проверки raw согласованы с командой;
  installer/updater проверяют полноту новых ресурсов до записи.
  Вложенные пути категорий и `.`/`..` отклоняются как ошибка профиля,
  чтобы выбор scope и проверка дерева единиц были согласованы.
  [#20](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/20).

- Проверка и обновление полного установленного wiki-набора с GitHub:
  `bin/wiki/update --check`, интерактивное обновление и `--force` без вопроса,
  каналы `main`/`release`, отдельный `skill-version.json` с хешами и правами
  файлов, backup и восстановление при ошибке записи. Профиль и корпус
  сохраняются; старые установки получают
  manifest через `scripts/update.py`. Навыки предлагают доступное обновление
  после одной разрешённой проверки в начале сессии.
  ([#7](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/7)).

- Выбор агента при установке: меню для Claude Code, Codex и OpenCode или
  параметр `--agent claude|codex|opencode` для запуска без меню. Полный набор
  навыков устанавливается в `.agents/skills/`; для Claude Code добавляются
  относительные ссылки из `.claude/skills/`. `--dry-run` показывает агента и
  целевые пути до записи. Без TTY и без параметров выбора используется Codex
  с прежними путями установки; `--claude` совместим с `--agent claude`.
  ([#6](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/6),
  [#16](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/16)).

- Команда `bin/wiki/doctor` проверяет пути wiki-профиля и доступность OpenSpec
  CLI и skills для Codex, Claude Code и OpenCode. Она показывает найденные
  пути и подсказки в текстовом или JSON-отчёте, поддерживает строгую проверку
  и таймаут CLI, сохраняет правильный executable при относительном `PATH`,
  работает только на чтение и переносится установщиком.
  OpenSpec остаётся необязательным. Проверка файлов навыков не подтверждает
  их загрузку активным агентом или полноту workflow profile.
  ([#4](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/4)).

- Локальный навык `pdlc-wiki-maintainer`: изменения через issue и PR в `dev`,
  обязательная запись changelog внутри PR, снятие всех замечаний перед merge
  и продвижение `dev → main` через релизный PR и GitHub milestone.
  ([#5](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/5)).

### Fixed

- Уточнены ручная связь issue с PR в `dev` и закрытие выполненного запроса
  после merge в `dev`: `Closes #N` для PR вне default branch не закрывает
  issue, поэтому завершение задачи milestone проверяется явно.
  ([#5](https://github.com/mesilov/pdlc-llm-wiki4sdlc-skill/issues/5)).
