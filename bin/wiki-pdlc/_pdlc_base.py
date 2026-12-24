"""Locate the installed llm-wiki-skill kit that this add-on extends.

The add-on ships no copy of the base kit. Shared helpers come from the
installed bin/wiki/_core.py, which is the base kit's internal module: every
name used here is listed in CORE_NAMES and checked at load time.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE_MANIFEST = 'skill-version.json'
BASE_FILES = ('bin/wiki/_core.py', '.agents/skills/wiki-query/SKILL.md',
              '.agents/skills/wiki-query/references/contract.md')
CORE_NAMES = ('Finding', 'WikiError', 'is_within', 'relative_path', 'without_code_lines')
INSTALL_HINT = ('установите llm-wiki-skill в этот проект: '
                'https://github.com/mesilov-llm-wiki/llm-wiki-skill')
VERSION = re.compile(r'v?(\d+)\.(\d+)\.(\d+)(.*)\Z')


class BaseKitError(RuntimeError):
    """The base kit is absent or cannot serve this add-on."""


def requirement(directory: Path = HERE) -> dict:
    """Read which base kit this add-on needs; the file is part of the add-on."""
    try:
        data = json.loads((directory / 'base.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise BaseKitError(f'Неполная надстройка: bin/wiki-pdlc/base.json: {error}') from error
    return parse_requirement(data)


def parse_requirement(data) -> dict:
    repositories = data.get('repositories') if isinstance(data, dict) else None
    version = data.get('min_version') if isinstance(data, dict) else None
    if (not isinstance(repositories, list) or not repositories or
            not all(isinstance(item, str) and item for item in repositories) or
            not isinstance(version, str) or version_key(version) is None):
        raise BaseKitError('Неполная надстройка: неверный bin/wiki-pdlc/base.json')
    return {'repositories': repositories, 'min_version': version}


def version_key(value) -> tuple | None:
    """Order release tags; a pre-release sorts before its release."""
    match = VERSION.match(value) if isinstance(value, str) else None
    if match is None:
        return None
    return (int(match[1]), int(match[2]), int(match[3]), 0 if match[4] else 1)


def base_state(root: Path, needed: dict | None = None) -> dict:
    """Describe the base kit installed in root without importing its code.

    status: ok — the version is known and sufficient; unknown — the kit is
    installed from a branch or a modified checkout, so its version cannot be
    compared; missing, foreign, old — the add-on cannot work.
    """
    needed = needed or requirement()
    state = {'status': 'missing', 'version': None, 'repository': None,
             'min_version': needed['min_version'], 'message': ''}
    path = root / BASE_MANIFEST
    try:
        manifest = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
    except (OSError, ValueError) as error:
        state['message'] = f'{BASE_MANIFEST} не читается: {error}'
        return state
    absent = [name for name in BASE_FILES if not (root / name).is_file()]
    if not isinstance(manifest, dict):
        state['message'] = f'нет {BASE_MANIFEST}; {INSTALL_HINT}'
        return state
    state['repository'] = manifest.get('repository')
    state['version'] = manifest.get('version')
    if state['repository'] not in needed['repositories']:
        state['status'] = 'foreign'
        state['message'] = (f'{BASE_MANIFEST} относится к {state["repository"]}, '
                            'а не к llm-wiki-skill')
        return state
    if absent:
        state['message'] = 'нет файлов базового набора: ' + ', '.join(absent)
        return state
    installed = version_key(state['version'])
    if installed is None:
        state['status'] = 'unknown'
        state['message'] = ('версия базового набора неизвестна (канал main или изменённый checkout); '
                            f'нужна не ниже {needed["min_version"]}')
    elif installed < version_key(needed['min_version']):
        state['status'] = 'old'
        state['message'] = (f'базовый набор {state["version"]} ниже {needed["min_version"]}; '
                            'обновите его: bin/wiki/update')
    else:
        state['status'] = 'ok'
        state['message'] = f'базовый набор {state["version"]}'
    return state


def require_base(root: Path, needed: dict | None = None) -> dict:
    state = base_state(root, needed)
    if state['status'] not in ('ok', 'unknown'):
        raise BaseKitError('Базовый набор llm-wiki-skill: ' + state['message'])
    return state


def load_core():
    """Import bin/wiki/_core.py of the base kit installed next to this add-on."""
    directory = HERE.parent / 'wiki'
    if not (directory / '_core.py').is_file():
        raise BaseKitError('Базовый набор llm-wiki-skill: нет bin/wiki/_core.py; ' + INSTALL_HINT)
    # Appended, not inserted: add-on modules keep priority over base modules.
    if str(directory) not in sys.path:
        sys.path.append(str(directory))
    try:
        import _core
    except Exception as error:  # the base kit is foreign code for this add-on
        raise BaseKitError(f'Базовый набор llm-wiki-skill: bin/wiki/_core.py не загружается: {error}') from error
    absent = [name for name in CORE_NAMES if not hasattr(_core, name)]
    if absent:
        raise BaseKitError('Базовый набор llm-wiki-skill несовместим с надстройкой: в bin/wiki/_core.py нет '
                           + ', '.join(absent) + '; обновите надстройку: bin/wiki-pdlc/update')
    return _core
