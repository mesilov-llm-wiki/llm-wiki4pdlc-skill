#!/usr/bin/env python3
"""Install the PDLC add-on into a project that already has llm-wiki-skill.

The base kit is never copied or changed: the add-on brings only its own
skills, bin/wiki-pdlc/ and its own manifest.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT / 'bin/wiki-pdlc'))
# Validate the helpers before importing them; the ordinary inventory validates
# every remaining resource once these bootstrap dependencies are available.
for helper in ('_pdlc_kit.py', '_pdlc_base.py'):
    for component in (KIT / 'bin', KIT / 'bin/wiki-pdlc', KIT / 'bin/wiki-pdlc' / helper):
        if component.is_symlink():
            print(f'Ошибка установки: запись через symlink запрещена: {component}', file=sys.stderr)
            raise SystemExit(2)
    if not (KIT / 'bin/wiki-pdlc' / helper).is_file():
        print(f'Ошибка установки: Неполная надстройка: bin/wiki-pdlc/{helper}', file=sys.stderr)
        raise SystemExit(2)
from _pdlc_base import BASE_MANIFEST, BaseKitError, require_base
from _pdlc_kit import (CLI, LEGACY_REPOSITORIES, MANIFEST, REPOSITORY, SKILLS, check_destination,
                       kit_files, make_manifest, manifest_bytes, read_manifest, source_identity)

BASE_SKILL = 'wiki-query'
PROFILE = 'wiki.config.json'
SCHEMA = 'knowledge/SCHEMA.md'
SCHEMA_SECTION = 'templates/wiki/schema-section.md'
SCHEMA_HEADING = '## Расширение PDLC'
AGENTS_LINE = ('Перед процедурами wiki-* читай навык wiki-pdlc: он дополняет правила llm-wiki '
               'слоями, линзами, решениями и трассировкой.')


def reject_legacy_kit(root: Path) -> None:
    """Standalone kit 0.1.0 owns the paths that now belong to the base kit."""
    path = root / BASE_MANIFEST
    try:
        repository = json.loads(path.read_text(encoding='utf-8')).get('repository')
    except (OSError, ValueError, AttributeError):
        return
    if repository in LEGACY_REPOSITORIES:
        raise ValueError('в проекте установлен самостоятельный комплект PDLC 0.1.0. '
                         'С версии 0.2.0 это надстройка над llm-wiki-skill; '
                         'порядок перехода описан в CHANGELOG.md надстройки')


def uses_claude_links(root: Path) -> bool:
    """Follow the choice made when the base kit was installed."""
    alias = root / '.claude/skills' / BASE_SKILL
    return alias.is_symlink() and alias.resolve() == (root / '.agents/skills' / BASE_SKILL).resolve()


def schema_addition(root: Path):
    """Return (path, new text) when the schema lacks the add-on section."""
    schema = root / SCHEMA
    check_destination(schema, root)
    if not schema.is_file():
        return None
    text = schema.read_text(encoding='utf-8')
    if SCHEMA_HEADING in text.splitlines():
        return None
    section = (KIT / SCHEMA_SECTION).read_text(encoding='utf-8')
    return schema, text.rstrip('\n') + '\n\n' + section


def installation_plan(root: Path, init_wiki: bool, managed):
    files = []
    for relative in managed:
        if relative.startswith('.agents/skills/'):
            source = KIT / 'skills' / Path(relative).relative_to('.agents/skills')
        else:
            source = KIT / relative
        files.append((source, root / relative))
    addition = None
    if init_wiki:
        for relative in (SCHEMA_SECTION, 'templates/wiki/' + PROFILE):
            check_destination(KIT / relative, KIT)
            if not (KIT / relative).is_file():
                raise ValueError(f'Неполная надстройка: {relative}')
        if not (root / SCHEMA).is_file():
            raise ValueError(f'нет {SCHEMA}: сначала создайте корпус установщиком llm-wiki-skill '
                             'с --init-wiki')
        # The profile is project data: an existing one is kept as it is.
        check_destination(root / PROFILE, root)
        if not (root / PROFILE).exists():
            files.append((KIT / 'templates/wiki' / PROFILE, root / PROFILE))
        addition = schema_addition(root)
    copies = []
    for source, target in files:
        check_destination(target, root)
        if target.exists():
            if not target.is_file() or target.read_bytes() != source.read_bytes():
                raise ValueError(f'Конфликт: существующий файл не будет перезаписан: {target}')
            relative = target.relative_to(root).as_posix()
            if relative in managed and stat.S_IMODE(target.stat().st_mode) != managed[relative][1]:
                raise ValueError(f'Конфликт: права существующего файла отличаются: {target}')
        else:
            copies.append((source, target))
    links = []
    if uses_claude_links(root):
        for name in SKILLS:
            alias = root / '.claude/skills' / name
            canonical = root / '.agents/skills' / name
            check_destination(alias, root, alias=True)
            if alias.is_symlink() and alias.resolve() == canonical.resolve():
                continue
            if alias.exists() or alias.is_symlink():
                raise ValueError(f'Конфликт: существующий путь не будет заменён: {alias}')
            links.append((alias, canonical))
    return copies, links, addition


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, help='project where llm-wiki-skill is already installed')
    parser.add_argument('--init-wiki', action='store_true',
                        help='also add the profile and the add-on section of knowledge/SCHEMA.md')
    parser.add_argument('--channel', choices=('main', 'release'), help='update channel; retain installed channel by default')
    parser.add_argument('--dry-run', action='store_true', help='check conflicts and show planned writes')
    args = parser.parse_args()
    root = args.project.resolve()
    try:
        if not root.is_dir():
            raise ValueError(f'Каталог проекта не существует: {root}')
        if root == KIT or KIT.is_relative_to(root):
            raise ValueError('Устанавливайте надстройку в отдельный целевой проект')
        reject_legacy_kit(root)
        base = require_base(root)
        existing = read_manifest(root)
        if existing and existing['repository'] != REPOSITORY:
            raise ValueError(f'Конфликт: {MANIFEST} относится к другому repository')
        managed = kit_files(KIT)
        if existing and set(existing['files']) - set(managed):
            raise ValueError('Конфликт: для удаления старых ресурсов используйте bin/wiki-pdlc/update')
        channel = args.channel or (existing['channel'] if existing else 'main')
        manifest = make_manifest(managed, REPOSITORY, channel, **source_identity(KIT))
        content = manifest_bytes(manifest)
        manifest_path = root / MANIFEST
        write_manifest = not manifest_path.exists() or manifest_path.read_bytes() != content
        copies, links, addition = installation_plan(root, args.init_wiki, managed)
        plan = 'План' if args.dry_run else None
        print(f'Проект: {root}')
        print('Базовый набор: ' + base['message'].removeprefix('базовый набор '))
        print(f'Навыки надстройки: .agents/skills/; CLI: {CLI}/')
        if links:
            print('Обнаружение Claude Code: .claude/skills/ -> .agents/skills/, как у базового набора')
        for source, target in copies:
            print(f'{plan or "Копирование"}: {target.relative_to(root)}')
            if not args.dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        for alias, canonical in links:
            relative = os.path.relpath(canonical, alias.parent)
            print(f'{plan or "Ссылка"}: {alias.relative_to(root)} -> {relative}')
            if not args.dry_run:
                alias.parent.mkdir(parents=True, exist_ok=True)
                alias.symlink_to(relative, target_is_directory=True)
        if addition:
            schema, text = addition
            print(f'{plan or "Дополнение"}: {schema.relative_to(root)} (раздел «Расширение PDLC»)')
            if not args.dry_run:
                schema.write_text(text, encoding='utf-8')
        if write_manifest:
            print(f'{plan or "Запись"}: {MANIFEST}')
            if not args.dry_run:
                manifest_path.write_bytes(content)
        print(f'Файлов: {len(copies)}; ссылок: {len(links)}. Файлы базового набора не изменены.')
        if args.init_wiki and not any(target == root / PROFILE for _source, target in copies):
            print(f'Профиль сохранён: {PROFILE}; проверьте его командой {CLI}/doctor.')
        if not args.init_wiki and schema_addition(root):
            print(f'В {SCHEMA} нет раздела «Расширение PDLC»: базовые навыки не узнают о правилах '
                  'надстройки. Добавьте его флагом --init-wiki или вручную из '
                  f'{SCHEMA_SECTION}.')
        print('AGENTS.md задаётся проектом. Рекомендуемая строка: ' + AGENTS_LINE)
        return 0
    except (ValueError, OSError, BaseKitError) as error:
        print(f'Ошибка установки: {error}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('\nУстановка прервана.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
