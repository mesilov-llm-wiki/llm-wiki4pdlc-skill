#!/usr/bin/env python3
"""Prepare a project with the standalone PDLC kit 0.1.0 for the add-on.

Removes the old kit by its manifest and converts wiki.config.json. Shows the
plan by default and writes only with --write. raw/ and knowledge/ are never
changed: the corpus is migrated by the commands of llm-wiki-skill.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path, PurePosixPath
from uuid import uuid4

KIT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT / 'bin/wiki-pdlc'))
from _pdlc_base import BASE_MANIFEST  # noqa: E402
from _pdlc_fields import ALLOWED, PROFILE, REMOVED, REMOVED_DOCUMENTS  # noqa: E402
from _pdlc_kit import LEGACY_REPOSITORIES, check_destination  # noqa: E402

OLD_SKILLS = ('wiki-audit', 'wiki-decide', 'wiki-ingest', 'wiki-lint', 'wiki-merge',
              'wiki-query', 'wiki-research', 'wiki-update')
OLD_CLI = ('bin', 'wiki')
BACKUPS = '.wiki-kit-backups'
BASE_URL = 'https://github.com/mesilov-llm-wiki/llm-wiki-skill'
UNIT = re.compile(r'\d{4}-\d{2}-\d{2}-.+')
# Fields whose values the project may want to keep in its own instructions.
PROJECT_FIELDS = ('project_name', 'context', 'language')
# Wording of the 0.1.0 seed schema that contradicts the base kit.
SCHEMA_MARKERS = ('raw_categories', 'raw_root', 'knowledge_root', 'glossary_sort', '<topic>',
                  '<category>', '--okf-only', 'OKF v0.2')


def old_path(value) -> bool:
    """A path the 0.1.0 kit could own: its CLI or one of its eight skills."""
    if not isinstance(value, str) or '\\' in value or '\x00' in value:
        return False
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or any(
            part in ('', '.', '..') for part in path.parts):
        return False
    return ((len(path.parts) >= 3 and path.parts[:2] == OLD_CLI) or
            (len(path.parts) >= 4 and path.parts[:2] == ('.agents', 'skills') and
             path.parts[2] in OLD_SKILLS))


def read_legacy_manifest(root: Path) -> dict | None:
    """Return the manifest of kit 0.1.0, or None when another kit owns the file."""
    path = root / BASE_MANIFEST
    check_destination(path, root)
    if not path.exists():
        return None
    try:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, UnicodeError) as error:
        raise ValueError(f'{BASE_MANIFEST} не читается: {error}') from error
    if not isinstance(manifest, dict) or manifest.get('repository') not in LEGACY_REPOSITORIES:
        return None
    files = manifest.get('files')
    if not isinstance(files, dict) or not files:
        raise ValueError(f'{BASE_MANIFEST}: нет списка файлов прежнего комплекта')
    for relative, digest in files.items():
        if not old_path(relative) or not isinstance(digest, str):
            raise ValueError(f'{BASE_MANIFEST}: путь вне прежнего комплекта: {relative!r}')
    return manifest


def kit_plan(root: Path, manifest: dict) -> dict:
    """Sort the files of the old kit: delete unchanged ones, keep edited ones."""
    plan = {'delete': [], 'backup': [], 'missing': [], 'links': [], 'unknown': []}
    for relative, digest in sorted(manifest['files'].items()):
        path = root / relative
        check_destination(path, root)
        if not path.exists():
            plan['missing'].append(relative)
        elif not path.is_file():
            raise ValueError(f'Конфликт: {relative} не является файлом')
        elif hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            plan['delete'].append(relative)
        else:
            plan['backup'].append(relative)
    for name in OLD_SKILLS:
        alias = root / '.claude/skills' / name
        canonical = root / '.agents/skills' / name
        if alias.is_symlink() and alias.resolve() == canonical.resolve():
            check_destination(alias, root, alias=True)
            plan['links'].append(alias.relative_to(root).as_posix())
    # Files the project added next to the kit stay where they are.
    owned = set(manifest['files'])
    for directory in (root.joinpath(*OLD_CLI), *(root / '.agents/skills' / name for name in OLD_SKILLS)):
        if directory.is_dir() and not directory.is_symlink():
            for path in sorted(directory.rglob('*')):
                relative = path.relative_to(root).as_posix()
                if (path.is_file() or path.is_symlink()) and relative not in owned and \
                        '__pycache__' not in path.parts:
                    plan['unknown'].append(relative)
    return plan


def corpus_root(values: dict) -> tuple[str | None, str | None]:
    """Turn raw_root and knowledge_root into corpus_root; return (value, blocker)."""
    corpus = values.get('corpus_root', '.')
    if 'raw_root' not in values and 'knowledge_root' not in values:
        return (corpus if 'corpus_root' in values else None), None
    raw = values.get('raw_root', (PurePosixPath(str(corpus)) / 'raw').as_posix())
    knowledge = values.get('knowledge_root', (PurePosixPath(str(corpus)) / 'knowledge').as_posix())
    if not isinstance(raw, str) or not isinstance(knowledge, str):
        return None, 'raw_root и knowledge_root должны быть строками'
    raw_path, knowledge_path = PurePosixPath(raw), PurePosixPath(knowledge)
    if (raw_path.name == 'raw' and knowledge_path.name == 'knowledge' and
            raw_path.parent == knowledge_path.parent):
        parent = raw_path.parent.as_posix()
        return (None if parent == '.' else parent), None
    return None, (f'raw_root={raw!r} и knowledge_root={knowledge!r}: базовому набору нужны соседние '
                  'каталоги raw/ и knowledge/. Переименуйте каталоги (например, git mv), '
                  'исправьте ссылки между ними и запустите команду снова')


def profile_plan(root: Path) -> dict | None:
    """Describe how wiki.config.json changes; None when there is no profile."""
    path = root / PROFILE
    check_destination(path, root)
    if not path.exists():
        return None
    try:
        values = json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, UnicodeError) as error:
        raise ValueError(f'{PROFILE} не читается: {error}') from error
    if not isinstance(values, dict):
        raise ValueError(f'{PROFILE}: ожидается JSON object')
    notes, manual = [], []
    corpus, blocker = corpus_root(values)
    if blocker:
        return {'path': path, 'old': values, 'new': None, 'notes': notes, 'manual': [blocker]}
    result = {key: value for key, value in values.items() if key not in REMOVED}
    result.pop('corpus_root', None)
    if corpus is not None:
        result = {'corpus_root': corpus, **result}
        if 'corpus_root' not in values:
            notes.append(f'raw_root и knowledge_root заменены на corpus_root={corpus!r}')
    elif 'raw_root' in values or 'knowledge_root' in values:
        notes.append('raw_root и knowledge_root удалены: корпус лежит в корне проекта')
    for key in sorted(set(values) & set(REMOVED) - {'raw_root', 'knowledge_root'}):
        notes.append(f'{key} удалено: {REMOVED[key]}')
    kept = [f'{key}={values[key]!r}' for key in PROJECT_FIELDS if key in values]
    if kept:
        manual.append('перенесите в инструкции проекта (AGENTS.md), если значения нужны: '
                      + ', '.join(kept))
    categories = values.get('raw_categories')
    if isinstance(categories, list) and sorted(map(str, categories)) != ['research', 'sources']:
        manual.append(f'raw_categories={categories!r}: базовый набор знает только raw/sources/ и '
                      'raw/research/; единицы других категорий перенесите в одну из них')
    documents = values.get('documents')
    if isinstance(documents, dict):
        documents = dict(documents)
        for name, expected in REMOVED_DOCUMENTS.items():
            if name not in documents:
                continue
            value = documents.pop(name)
            notes.append(f'documents.{name} удалено: имя страницы задаёт базовый набор')
            if value != expected:
                current = 'страница отключена' if value is None else f'сейчас {value!r}'
                manual.append(f'documents.{name}: базовый набор ожидает knowledge/{expected}; '
                              f'{current}. Переименуйте или создайте страницу')
        if documents:
            result['documents'] = documents
        else:
            result.pop('documents', None)
    unknown = sorted(set(result) - ALLOWED)
    if unknown:
        manual.append('неизвестные поля останутся ошибкой профиля: ' + ', '.join(unknown))
    return {'path': path, 'old': values, 'new': result, 'notes': notes, 'manual': manual}


def topic_units(root: Path, profile: dict | None) -> list[str]:
    """Find raw units inside topic folders; the base kit expects them one level up."""
    raw = corpus_directory(root, profile) / 'raw'
    found = []
    if raw.is_dir() and not raw.is_symlink():
        for unit in sorted(raw.glob('*/*/*')):
            if unit.is_dir() and UNIT.fullmatch(unit.name) and not UNIT.fullmatch(unit.parent.name):
                found.append(unit.relative_to(root).as_posix())
    return found


def corpus_directory(root: Path, profile: dict | None) -> Path:
    if profile and isinstance(profile.get('new'), dict):
        value = profile['new'].get('corpus_root')
        if isinstance(value, str) and '..' not in PurePosixPath(value).parts and \
                not PurePosixPath(value).is_absolute():
            return root / value
    return root


def schema_lines(root: Path, profile: dict | None) -> list[int]:
    """Lines of the project schema that still describe the 0.1.0 layout.

    The base contract gives the schema priority, so a stale description of the
    raw tree or of removed profile fields would override the new rules.
    """
    schema = corpus_directory(root, profile) / 'knowledge/SCHEMA.md'
    if not schema.is_file() or schema.is_symlink():
        return []
    try:
        lines = schema.read_text(encoding='utf-8').splitlines()
    except (OSError, UnicodeError):
        return []
    return [number for number, line in enumerate(lines, 1)
            if any(marker in line for marker in SCHEMA_MARKERS)]


def remove_empty(directory: Path, root: Path) -> None:
    """Remove directories emptied by the migration, never beyond the project root."""
    if not directory.is_dir() or directory.is_symlink():
        return
    for path in sorted(directory.rglob('*'), reverse=True):
        if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
            path.rmdir()
    current = directory
    while current != root and current.is_dir() and not any(current.iterdir()):
        current.rmdir()
        current = current.parent


def apply(root: Path, plan: dict | None, profile: dict | None) -> Path | None:
    """Back up everything that is not reproducible, then remove the old kit."""
    write_profile = bool(profile and profile['new'] is not None and profile['new'] != profile['old'])
    if not plan and not write_profile:
        return None
    backup = root / BACKUPS / uuid4().hex
    check_destination(backup, root)
    backup.mkdir(parents=True)
    saved = ([BASE_MANIFEST, *plan['backup']] if plan else []) + ([PROFILE] if write_profile else [])
    for relative in saved:
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / relative, target)
    if plan:
        for relative in (*plan['delete'], *plan['backup'], *plan['links'], BASE_MANIFEST):
            (root / relative).unlink()
        for directory in (root.joinpath(*OLD_CLI),
                          *(root / '.agents/skills' / name for name in OLD_SKILLS),
                          root / '.claude/skills'):
            remove_empty(directory, root)
    if write_profile:
        profile['path'].write_text(
            json.dumps(profile['new'], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return backup


def report(root: Path, plan: dict | None, profile: dict | None, units: list[str],
           schema: list[int], write: bool) -> list[str]:
    """Print the plan and return the steps that the command cannot do itself."""
    manual = []
    verb = 'Удалён' if write else 'План: удалить'
    print(f'Проект: {root}')
    if plan is None:
        print(f'Прежний комплект 0.1.0 не найден: {BASE_MANIFEST} отсутствует или принадлежит другому набору.')
    else:
        print(f'Прежний комплект 0.1.0: неизменённых файлов {len(plan["delete"])}, '
              f'изменённых {len(plan["backup"])}, отсутствующих {len(plan["missing"])}, '
              f'ссылок .claude/skills {len(plan["links"])}.')
        groups: dict[str, int] = {}
        for relative in plan['delete']:
            parts = PurePosixPath(relative).parts
            group = '/'.join(parts[:2] if parts[:2] == OLD_CLI else parts[:3]) + '/'
            groups[group] = groups.get(group, 0) + 1
        for group, count in groups.items():
            print(f'{verb}: {group} — неизменённых файлов: {count}')
        for relative in plan['backup']:
            print(('Сохранён в backup и удалён' if write else 'План: сохранить в backup и удалить')
                  + f': {relative}')
        for relative in plan['links']:
            print(f'{verb}: {relative}')
        print(('Сохранён в backup и удалён' if write else 'План: сохранить в backup и удалить')
              + f': {BASE_MANIFEST}')
        for relative in plan['unknown']:
            print(f'Оставлен (не из комплекта): {relative}')
        if plan['unknown']:
            manual.append('файлы не из комплекта оставлены в bin/wiki/ и каталогах навыков; '
                          'перенесите их, если установщик llm-wiki-skill сообщит конфликт')
    if profile is None:
        print(f'{PROFILE}: нет; действуют значения по умолчанию.')
    elif profile['new'] is None:
        print(f'{PROFILE}: не изменён, нужен ручной шаг.')
    elif profile['new'] == profile['old']:
        print(f'{PROFILE}: изменений нет.')
    else:
        print(f'{PROFILE}: ' + ('переведён, прежняя версия в backup.' if write else 'план перевода.'))
        for note in profile['notes']:
            print('  ' + note)
        print('  Новое содержимое: ' + json.dumps(profile['new'], ensure_ascii=False))
    if profile:
        manual.extend(profile['manual'])
    if units:
        print(f'Единицы raw в папках тем: {len(units)}. Примеры: ' + ', '.join(units[:3]))
        print('  Их перенесёт команда базового набора bin/wiki/migrate --raw-layout: шаг 3 ниже.')
    if schema:
        numbers = ', '.join(map(str, schema[:12])) + (' …' if len(schema) > 12 else '')
        print(f'knowledge/SCHEMA.md описывает прежнюю раскладку или профиль: строки {numbers}.')
        manual.append('исправьте в knowledge/SCHEMA.md описание дерева raw и полей профиля: схема имеет '
                      'приоритет перед правилами базового набора')
    return manual


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, help='project with the standalone kit 0.1.0')
    parser.add_argument('--write', action='store_true',
                        help='remove the old kit and rewrite the profile; default: show the plan')
    args = parser.parse_args(argv)
    root = args.project.resolve()
    try:
        if not root.is_dir():
            raise ValueError(f'Каталог проекта не существует: {root}')
        if root == KIT or KIT.is_relative_to(root):
            raise ValueError('Запускайте переход для отдельного целевого проекта')
        manifest = read_legacy_manifest(root)
        plan = kit_plan(root, manifest) if manifest else None
        profile = profile_plan(root)
        units = topic_units(root, profile)
        schema = schema_lines(root, profile)
        if args.write:
            # The whole plan is checked above; nothing is written when it fails.
            check_destination(root / BACKUPS, root)
            backup = apply(root, plan, profile)
        manual = report(root, plan, profile, units, schema, args.write)
        if args.write and backup:
            print('Резервная копия: ' + backup.relative_to(root).as_posix())
        if not args.write:
            print('Ничего не записано. Для выполнения добавьте --write.')
        if manual:
            print('Требует ручного шага:')
            for index, step in enumerate(manual, 1):
                print(f'  {index}. {step}')
        claude = bool(plan and plan['links'])
        print('Дальше:')
        print(f'  1. Установите llm-wiki-skill ({BASE_URL}): python3 scripts/install.py {root}'
              + (' --agent claude' if claude else '') + ' — из его checkout.')
        print(f'  2. Установите надстройку: python3 scripts/install.py {root} --init-wiki — из этого checkout.')
        print('  3. Перенесите единицы raw из папок тем командой базового набора: bin/wiki/migrate --raw-layout, '
              'затем bin/wiki/migrate --raw-layout --write.')
        print('  4. Переведите корпус на OKF командами базового набора: bin/wiki/migrate --raw, затем '
              'bin/wiki/migrate --raw --write.')
        print('  5. Проверьте: bin/wiki/lint --dry-run, bin/wiki/raw-lint, bin/wiki/okf-lint, bin/wiki-pdlc/lint, '
              'bin/wiki-pdlc/doctor.')
        print('Полный порядок и откат: docs/migration-0.2.0.md надстройки.')
        blocked = bool(profile and profile['new'] is None)
        return 1 if blocked else 0
    except (ValueError, OSError) as error:
        print(f'Ошибка перехода: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
