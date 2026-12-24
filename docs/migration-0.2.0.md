# Переход с 0.1.0 на 0.2.0

Версия 0.1.0 была самостоятельным комплектом из восьми навыков. С 0.2.0 это
надстройка над [llm-wiki-skill](https://github.com/mesilov-llm-wiki/llm-wiki-skill).
Обычная установка поверх 0.1.0 невозможна: `skill-version.json`, `bin/wiki/`
и пять каталогов навыков заняты прежними файлами, а установщики обоих
наборов чужие файлы не перезаписывают.

Порядок ниже проверен на временном проекте с комплектом 0.1.0 и единицами
raw в папках тем; после него проверки базового набора и `bin/wiki-pdlc/lint`
не сообщают ошибок. Качество инструкций навыков этим не подтверждается.

## Что куда переехало

| 0.1.0 | 0.2.0 |
| --- | --- |
| `wiki-query`, `wiki-ingest`, `wiki-research`, `wiki-update`, `wiki-lint` | Те же навыки из llm-wiki-skill |
| `wiki-merge` | Процедура `wiki-update`; правила PDLC — в `wiki-pdlc` |
| `wiki-decide`, `wiki-audit` | Навыки надстройки |
| `bin/wiki/lint`, `status`, `find-orphans`, `affected`, `raw-lint` | Команды llm-wiki-skill с теми же именами |
| Проверка имён решений, дублей H1 и карт трассировки в `bin/wiki/lint` | `bin/wiki-pdlc/lint` |
| `bin/wiki/lint --fix` | Удалено: порядок глоссария проверяет агент |
| `bin/wiki/trace` | `bin/wiki-pdlc/trace` |
| `bin/wiki/doctor` | `bin/wiki-pdlc/doctor`; `bin/wiki/doctor` базового набора проверяет только Python и клиент forge |
| `bin/wiki/update` | `bin/wiki/update` для базового набора и `bin/wiki-pdlc/update` для надстройки |
| `skill-version.json` | Manifest базового набора; manifest надстройки — `wiki-pdlc-version.json` |
| `raw/<категория>/<тема>/YYYY-MM-DD-slug/` | `raw/sources/YYYY-MM-DD-slug/` и `raw/research/YYYY-MM-DD-slug/` |

## Перед началом

- Нужны Python 3.10+ и PyYAML из `bin/wiki/requirements.txt` базового набора.
- Ведите переход в отдельной ветке Git и закоммитьте текущее состояние:
  откат выполняется средствами Git.
- Получите checkout надстройки 0.2.0 и checkout llm-wiki-skill 0.4.2 или новее.
- Обновите CI и инструкции проекта после перехода: имена команд изменились.

## 1. Снимите прежний комплект

Из checkout надстройки покажите план, затем выполните его:

```bash
python3 scripts/migrate.py /path/to/project
python3 scripts/migrate.py /path/to/project --write
```

Без `--write` команда ничего не записывает. С `--write` она:

- удаляет файлы прежнего комплекта, перечисленные в его `skill-version.json`,
  если их содержимое совпадает с manifest;
- изменённые вами файлы комплекта, прежний `skill-version.json` и прежний
  профиль сохраняет в `.wiki-kit-backups/<id>/` и только потом удаляет;
- удаляет ссылки `.claude/skills/wiki-*` на прежние навыки;
- оставляет на месте файлы, которых нет в manifest, и называет их;
- переводит `wiki.config.json` (см. следующий раздел).

`raw/` и `knowledge/` команда не меняет. Она только читает их и сообщает,
сколько единиц raw лежит в папках тем и какие строки `knowledge/SCHEMA.md`
описывают прежнюю раскладку.

Коды: 0 — план показан или выполнен; 1 — профиль требует ручного шага и
не изменён; 2 — ошибка, ничего не записано. Повторный запуск после
выполнения сообщает, что прежний комплект не найден.

## 2. Проверьте профиль

| Поле 0.1.0 | Что делает команда |
| --- | --- |
| `raw_root`, `knowledge_root` | Заменяет на `corpus_root`, если это соседние каталоги `raw` и `knowledge` |
| `raw_categories`, `scan_files`, `glossary_sort` | Удаляет |
| `project_name`, `context`, `language` | Удаляет и печатает значения |
| `documents.schema`, `index`, `glossary`, `log` | Удаляет |
| Остальные поля | Сохраняет |

Вручную остаётся:

- Раздельные корни. Если `raw_root` и `knowledge_root` не являются соседними
  каталогами `raw` и `knowledge`, команда профиль не меняет и возвращает код 1.
  Переименуйте каталоги (`git mv`), исправьте ссылки между ними и запустите
  команду снова.
- Свои имена страниц. Базовый набор ожидает `knowledge/SCHEMA.md`, `index.md`,
  `GLOSSARY.md` и `log.md`. Переименуйте страницы с другими именами и создайте
  отключённые.
- Свои категории raw. Единицы переносятся в `raw/sources/` или `raw/research/`.
- Имя, контекст и язык проекта. Если они нужны агенту, запишите их
  в `AGENTS.md` проекта.

Новые поля описаны в [профиле](../skills/wiki-pdlc/references/profile.md).

## 3. Установите базовый набор

Из checkout llm-wiki-skill, без `--init-wiki`: корпус уже есть.

```bash
python3 scripts/install.py /path/to/project
python3 scripts/install.py /path/to/project --agent claude
```

Вторая форма нужна, если прежний комплект был установлен с `--claude`:
команда перехода называет её в своём выводе. Если установщик сообщает
конфликт с файлом, оставленным в `bin/wiki/`, перенесите этот файл.

## 4. Установите надстройку

Из checkout надстройки:

```bash
python3 scripts/install.py /path/to/project --init-wiki
```

Существующий профиль сохраняется. В `knowledge/SCHEMA.md` добавляется раздел
«Расширение PDLC»; остальной текст схемы не меняется.

## 5. Исправьте схему

Контракт базового набора даёт `knowledge/SCHEMA.md` приоритет. Схема из
начального корпуса 0.1.0 описывает дерево `<raw_root>/<category>/<topic>/…`,
`raw_categories`, форму OKF v0.2 и `raw-lint --okf-only`. Пока эти строки
остаются, базовые навыки будут им следовать. Удалите или перепишите строки,
которые назвала команда перехода. Таблицу слоёв и линз оставьте либо замените
ссылкой на добавленный раздел.

## 6. Перенесите единицы raw

Базовый набор считает папки тем нарушением раскладки (`E_RAW_LAYOUT`) и пока
не переносит их сам: запрос —
[llm-wiki-skill#86](https://github.com/mesilov-llm-wiki/llm-wiki-skill/issues/86).
После его выпуска используйте `bin/wiki/migrate --raw-layout`. До тех пор:

1. Перенесите каждую единицу на уровень выше:
   `git mv raw/sources/<тема>/YYYY-MM-DD-slug raw/sources/`. При совпадении имён
   добавьте тему к slug.
2. Удалите опустевшие папки тем.
3. Исправьте ссылки на единицы: в тексте страниц `knowledge/`, в их
   `sources[].resource` и в README других единиц.
4. В README каждой единицы `raw/sources/` добавьте дату получения:
   `x-llmwiki-retrieved: "YYYY-MM-DD"`. В 0.1.0 её хранили имя папки и текст
   README. Без поля `raw-lint` сообщает `E_RAW_DATE`. Дату не выдумывайте:
   если она неизвестна, выясните её до записи.
5. Замените `raw/README.md`, `raw/sources/README.md` и `raw/research/README.md`
   файлами из `templates/wiki/raw/` базового набора либо добавьте в них
   frontmatter: иначе `okf-lint` предупреждает `W120`.

Вложения единиц не меняются. Тему, которую хранила папка, при необходимости
назовите в тексте README единицы.

## 7. Переведите корпус на OKF 0.3

```bash
bin/wiki/migrate --raw
bin/wiki/migrate --raw --write
```

Первая команда показывает план, вторая записывает. Флаг `--raw` передавайте
в обоих запусках: тогда план включает frontmatter единиц raw.
Порядок, заметки мигратора и вторая фаза (заполнение `description`, `type`
и `sources` страниц) описаны в
[руководстве базового набора](https://github.com/mesilov-llm-wiki/llm-wiki-skill/blob/main/docs/migration-0.3.0.md).
Проверьте вводный текст `knowledge/log.md`: новые даты идут сверху.

## 8. Проверьте результат

```bash
bin/wiki/lint --dry-run
bin/wiki/raw-lint
bin/wiki/okf-lint
bin/wiki/meta-lint
bin/wiki-pdlc/lint
bin/wiki-pdlc/doctor
```

Ошибок быть не должно. Предупреждения `meta-lint` о незаполненных метаданных —
работа второй фазы. При подключённом OpenSpec запустите
`bin/wiki-pdlc/trace --json`: перенос страниц меняет fingerprint, и прежняя
смысловая проверка карт становится устаревшей.

Добавьте в `AGENTS.md` строку, которую печатает установщик надстройки, и
замените в CI и инструкциях прежние имена команд по таблице выше.

## Откат

- В ветке Git: `git checkout` прежней ветки или `git reset --hard` на коммит
  до перехода. Удалите неотслеживаемые каталоги `.wiki-kit-backups/`,
  `bin/wiki-pdlc/` и новые навыки, если они не были закоммичены.
- Без Git: изменённые файлы прежнего комплекта, его manifest и профиль лежат
  в `.wiki-kit-backups/<id>/`. Неизменённые файлы восстановите повторной
  установкой комплекта из тега `0.1.0` после удаления обоих новых наборов.
  Страницы, записанные `bin/wiki/migrate --write` вне Git, восстановите из
  backup мигратора.
