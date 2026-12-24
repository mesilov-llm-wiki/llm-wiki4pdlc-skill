# PDLC LLM Wiki Skills

Надстройка над набором [llm-wiki-skill](https://github.com/mesilov-llm-wiki/llm-wiki-skill).
Базовый набор ведёт wiki в Git: сохраняет источники, пишет и обновляет
страницы, ведёт глоссарий и журнал, проверяет ссылки, raw и метаданные OKF.
Надстройка добавляет то, чего в нём нет: слои знаний, тематические линзы
PDLC и SDLC, записи решений, аудит отдельных утверждений и трассировку
требований до сценариев OpenSpec.

Надстройка не содержит копии базового набора. Она ставится поверх него,
читает его контракт и запускается рядом с его командами. Файлы базового
набора установщик и обновление надстройки не меняют.

| Навык | Задача | Запись |
| --- | --- | --- |
| [wiki-pdlc](skills/wiki-pdlc/SKILL.md) | Правила PDLC для процедур базового набора: слои, линзы, метастраницы, трассировка | Нет |
| [wiki-decide](skills/wiki-decide/SKILL.md) | Предложение или запись решения | Да |
| [wiki-audit](skills/wiki-audit/SKILL.md) | Проверка оснований и свежести отдельных утверждений | По разрешению |

Навыки `wiki-query`, `wiki-ingest`, `wiki-research`, `wiki-update` и `wiki-lint`
принадлежат базовому набору. Объединение и разделение страниц выполняет
`wiki-update`; правила PDLC для них описаны в `wiki-pdlc`.

Набор сохраняет происхождение, противоречия и неизвестные. Факт, гипотеза,
решение, спецификация, реализация и наблюдение в runtime имеют разные
основания. Правила принятия решений, Git, CI и публикации задаёт целевой проект.

## Как надстройка подключается к базовым навыкам

Базовые навыки не знают о надстройке. Её правила доходят до них тремя путями:

1. Раздел «Расширение PDLC» в `knowledge/SCHEMA.md`. Контракт базового
   набора даёт схеме проекта приоритет, поэтому раздел читает каждая процедура.
   Его добавляет установщик с `--init-wiki`.
2. Описание навыка `wiki-pdlc`: агент загружает его перед процедурами `wiki-*`.
3. Строка в `AGENTS.md` проекта. Установщик печатает рекомендуемый текст
   и сам файл не меняет.

Общая точка расширения в контракте базового набора предложена в
[llm-wiki-skill#85](https://github.com/mesilov-llm-wiki/llm-wiki-skill/issues/85).

## Организация знаний

[Семь тематических линз](skills/wiki-pdlc/references/pdlc.md) охватывают вопросы PDLC и SDLC:
`product`, `discovery`, `experience`, `engineering`, `go-to-market`, `operations`, `measurement`.
Представления живут в `knowledge/views/<lens>/` и опираются на канонические страницы `domains`.
Линзы не задают статусы или обязательную последовательность работ.
Каталоги появляются по содержимому; существующая wiki сохраняет свою структуру.
PDLC содержит шесть этапов, а Validation проходит через все этапы.

### PDLC, SDLC и линзы

![Шесть этапов PDLC, перекрывающиеся работы SDLC, сквозная Validation и семь линз знаний](docs/diagrams/pdlc-sdlc-lenses.svg)

Длительности и перекрытия условные. Линзы доступны на протяжении всего цикла.

### Структура wiki

```mermaid
flowchart TB
    R["raw/<br/>sources/ · research/<br/>раскладку задаёт llm-wiki-skill"]

    subgraph K["knowledge/"]
        D["domains/<br/>Канонические факты и гипотезы"]

        V["views/<br/>product/ · discovery/ · experience/<br/>engineering/ · go-to-market/<br/>operations/ · measurement/"]

        C["decisions/<br/>Выбор, основания и статус"]

        I["inbox/<br/>Входящие идеи"]
        A["archive/<br/>Исторические материалы"]

        B["SCHEMA.md · index.md · GLOSSARY.md · log.md<br/>страницы llm-wiki-skill"]

        S["synthesis.md · ASSUMPTIONS.md<br/>OPEN-QUESTIONS.md<br/>метастраницы надстройки"]

        D -->|"знания для тематического синтеза"| V
        D -->|"основания выбора"| C
    end

    R -->|"источники для синтеза"| D
```

Views ссылаются на каноническое знание и добавляют выводы по своим вопросам.
Слои и метастраницы появляются с первым содержимым: установщик не создаёт
пустых каталогов и страниц-заглушек. Имена слоёв, метастраниц и набор линз
настраиваются в `wiki.config.json`.

## Установка

Нужны Python 3.10+ и установленный в проект llm-wiki-skill версии 0.4.2 или
новее. Минимальная версия записана в `bin/wiki-pdlc/base.json`. OpenSpec необязателен.

1. Установите базовый набор по его
   [инструкции](https://github.com/mesilov-llm-wiki/llm-wiki-skill#readme).
   Для новой wiki — с `--init-wiki`: он создаёт `raw/`, `knowledge/` и схему.
2. В checkout надстройки запустите её установщик:

```bash
python3 scripts/install.py /path/to/project --init-wiki --dry-run
python3 scripts/install.py /path/to/project --init-wiki
```

Установщик копирует три навыка в `.agents/skills/` и CLI в `bin/wiki-pdlc/`.
Если базовый набор установлен для Claude Code, для навыков надстройки
создаются такие же относительные ссылки в `.claude/skills/`; отдельного
выбора агента нет.

`--init-wiki` добавляет `wiki.config.json` и раздел «Расширение PDLC» в
`knowledge/SCHEMA.md`. Существующий текст схемы сохраняется; повторный
запуск раздел не дублирует. Без `--init-wiki` корпус не меняется, а
установщик сообщает, что раздела в схеме нет.

Установщик останавливается до записи, если:

- базового набора нет, он старее 0.4.2 или `skill-version.json` относится
  к другому репозиторию;
- в проекте стоит самостоятельный комплект PDLC 0.1.0;
- файл надстройки уже существует с другим содержимым или правами,
  либо путь проходит через symlink.

Если версия базового набора неизвестна (канал `main` или изменённый
checkout), установка продолжается, а `doctor` показывает предупреждение.

Установка создаёт `wiki-pdlc-version.json`: источник, канал обновлений,
commit и тег, SHA-256 и Unix-права файлов надстройки. `skill-version.json`
принадлежит базовому набору и не меняется. `AGENTS.md` и CI проекта
установщик не меняет; локальный `pdlc-wiki-maintainer` не копируется.

Настройте [профиль](skills/wiki-pdlc/references/profile.md): корень корпуса,
слои, метастраницы, линзы, имена и статусы решений, OpenSpec.
OpenSpec выключен: `openspec_root: null`. Для существующей интеграции
укажите её путь.

## Обновление

Каждый набор обновляется своей командой из корня целевого проекта:

```bash
bin/wiki/update --check          # базовый набор
bin/wiki-pdlc/update --check     # надстройка
bin/wiki-pdlc/update --check --json
bin/wiki-pdlc/update
bin/wiki-pdlc/update --force
```

`--check` только читает GitHub и установленный manifest. Обычный запуск
показывает доступную revision и план, затем спрашивает подтверждение;
без терминала он лишь сообщает предложение. `--force` обновляет без вопроса,
в том числе повторно ставит ту же revision.

Обновление надстройки меняет только её файлы: `bin/wiki-pdlc/` и три каталога
навыков. Если новая revision требует более нового базового набора, обновление
отклоняется до записи: сначала запустите `bin/wiki/update`. Обновление
базового набора файлы надстройки не трогает.

Канал `main` по умолчанию отслеживает изменения между релизами. Стабильные
GitHub Releases выбираются явно:

```bash
bin/wiki-pdlc/update --channel release --check
bin/wiki-pdlc/update --channel release
```

Канал сохраняется в `wiki-pdlc-version.json`. Отсутствие стабильного release
сообщает ошибку без перехода на `main`. Скачивается архив точного commit SHA;
скрипты из архива не исполняются.

Без `--force` локально изменённые содержимое или права файлов блокируют весь
план. `--force` заменяет их и сохраняет прежние файлы и manifest в
`.wiki-kit-backups/<id>/`. Профиль, `raw`, `knowledge`, `AGENTS.md`, CI,
ссылки и неизвестные файлы сохраняются. Symlinks в заменяемых путях
отклоняются даже с `--force`. При ошибке записи прежние файлы
восстанавливаются. Не обновляйте надстройку в её собственном checkout.

Коды: 0 — актуальная версия или успешное обновление; 1 — обновление доступно,
но не выполнено; 2 — ошибка вызова, сети, конфликта или базового набора.

## Проверки

Команды надстройки проверяют только то, что добавляет она. Из корня
целевого проекта:

```bash
bin/wiki-pdlc/doctor
bin/wiki-pdlc/lint
bin/wiki-pdlc/status
bin/wiki-pdlc/trace --json --require-reviewed
```

| Команда | Что делает |
| --- | --- |
| `doctor` | Базовый набор и его версия, раздел схемы, пути профиля, OpenSpec CLI и skills, Git remote и клиент `gh` или `glab` |
| `lint` | Имена файлов решений, дубли H1 внутри домена, карты трассировки |
| `status` | Счётчики доменов, представлений, решений и входящих идей |
| `trace` | Карты wiki ↔ OpenSpec до отдельных сценариев; работает при подключённом OpenSpec |

Ссылки, глоссарий, журнал, raw и метаданные проверяют команды базового
набора: `bin/wiki/lint`, `raw-lint`, `okf-lint`, `meta-lint`, `find-orphans`,
`affected`. Все команды надстройки работают только на чтение.

```bash
bin/wiki-pdlc/doctor --require-openspec --tools codex,claude,opencode
bin/wiki-pdlc/doctor --project /path/to/project --json
bin/wiki-pdlc/doctor --forge-network
bin/wiki-pdlc/doctor --require-forge --forge-remote origin --json
```

Без подключения OpenSpec отсутствие CLI и skills даёт предупреждение.
При заданном `openspec_root` либо `--require-openspec` это ошибка.
Проверка клиентов forge по умолчанию локальная; сеть включается явно и
выполняет только чтение. Коды `doctor`: 0 — без ошибок, 1 — проблемы
готовности, 2 — неверный вызов, корень или профиль. Область проверки,
каталоги skills и работа с GitHub и GitLab описаны в
[профиле](skills/wiki-pdlc/references/profile.md#самодиагностика).

[Trace](skills/wiki-pdlc/references/traceability.md) проверяет структуру карт.
Ручной статус `reviewed` и review fingerprint не подтверждают реализацию или
runtime; смысл проверяет агент. Коды `lint`: 0 — без ошибок, 1 — ошибки,
2 — неверный вызов или профиль.

## Переход с 0.1.0

Версия 0.1.0 была самостоятельным комплектом из восьми навыков с собственной
копией общего CLI. С 0.2.0 это надстройка, и переход несовместим с прежней
установкой:

- навыки `wiki-query`, `wiki-ingest`, `wiki-research`, `wiki-update`, `wiki-lint`
  и команды `bin/wiki/*` теперь ставит и обновляет llm-wiki-skill;
- `wiki-merge` удалён: объединение и разделение выполняет `wiki-update`;
- команды надстройки переехали в `bin/wiki-pdlc/`, manifest — в `wiki-pdlc-version.json`;
- раскладку raw задаёт базовый набор: `raw/sources/YYYY-MM-DD-slug/` и
  `raw/research/YYYY-MM-DD-slug/` без тематических папок;
- из профиля удалены `raw_root`, `knowledge_root`, `raw_categories`, `scan_files`,
  `glossary_sort`, `project_name`, `context`, `language` и имена схемы, индекса,
  глоссария и журнала. Каждое удалённое поле даёт ошибку с названием замены.

Установщик не ставит надстройку поверх комплекта 0.1.0. Полный перечень
изменений — в [CHANGELOG.md](CHANGELOG.md). Команда и пошаговый порядок
перехода готовятся в
[#32](https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill/issues/32);
перенос тематических папок raw — в
[llm-wiki-skill#86](https://github.com/mesilov-llm-wiki/llm-wiki-skill/issues/86).

## Разработка

Тесты ставят базовый набор и надстройку во временные проекты. Базовый набор
берётся по тегу `v0.4.2` и один раз клонируется в `tests/.cache/`:

```bash
python3 -m unittest discover -s tests -t .
WIKI_BASE_REF=main python3 -m unittest discover -s tests -t .
WIKI_BASE_KIT=/path/to/llm-wiki-skill python3 -m unittest discover -s tests -t .
```

`WIKI_BASE_REF` выбирает другой тег или ветку, `WIKI_BASE_KIT` — локальный
checkout без обращения к сети. Командам базового набора `raw-lint`, `okf-lint`
и `meta-lint` нужен PyYAML из его `bin/wiki/requirements.txt`.
Установку проверяют только на временном проекте.
См. [происхождение](docs/provenance.md).

## Лицензия

Набор распространяется под [MIT License](LICENSE).
Каждый навык содержит `license: MIT` в метаданных и полный текст `LICENSE`,
который копируется при установке.
