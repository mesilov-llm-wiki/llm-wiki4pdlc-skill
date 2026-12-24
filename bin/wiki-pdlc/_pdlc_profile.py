"""PDLC profile (wiki.config.json) and the corpus layout it describes.

The corpus itself — adjacent raw/ and knowledge/, the glossary, the log and
OKF mode — belongs to the base kit. The profile holds only what the add-on
adds: layers, lenses, meta pages, decision conventions and OpenSpec.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from _pdlc_base import load_core

core = load_core()
WikiError = core.WikiError
is_within = core.is_within
relative_path = core.relative_path

PROFILE = 'wiki.config.json'
ADDON_MANIFEST = 'wiki-pdlc-version.json'
DECISION_NAME = r'^\d{4}-(?:0[1-9]|1[0-2])-[a-z0-9]+(?:-[a-z0-9]+)*\.md$'
WINDOWS_ABSOLUTE = re.compile(r'^[A-Za-z]:[\\/]')
DOCUMENT_DEFAULTS = {'synthesis': 'synthesis.md', 'assumptions': 'ASSUMPTIONS.md',
                     'open_questions': 'OPEN-QUESTIONS.md'}
LAYER_DEFAULTS = {'domains': 'domains', 'views': 'views', 'decisions': 'decisions',
                  'inbox': 'inbox', 'archive': 'archive'}
DEFAULT_VIEWS = ('product', 'discovery', 'experience', 'engineering',
                 'go-to-market', 'operations', 'measurement')
DEFAULT_STATUSES = ('proposed', 'accepted', 'rejected', 'superseded')
ALLOWED = {'corpus_root', 'openspec_root', 'documents', 'layers', 'views',
           'decision_name_pattern', 'decision_statuses'}
# Fields of the 0.1.0 profile. Each one names what replaces it.
REMOVED = {
    'raw_root': 'корпус — каталог с соседними raw/ и knowledge/; задайте его в corpus_root',
    'knowledge_root': 'корпус — каталог с соседними raw/ и knowledge/; задайте его в corpus_root',
    'raw_categories': 'раскладку raw/sources/ и raw/research/ задаёт базовый набор',
    'scan_files': 'набор проверяемых файлов задаёт базовый набор',
    'glossary_sort': 'порядок записей глоссария проверяет агент по правилам базового набора',
    'project_name': 'имя проекта задают инструкции проекта',
    'context': 'предметный контекст задают инструкции проекта',
    'language': 'язык задают запрос и инструкции проекта',
}
REMOVED_DOCUMENTS = ('schema', 'index', 'glossary', 'log')


@dataclass(frozen=True)
class Layout:
    project: Path
    corpus: Path
    raw: Path
    knowledge: Path
    openspec: Path | None
    documents: dict[str, Path | None]
    layers: dict[str, Path]
    decision_pattern: re.Pattern
    decision_statuses: tuple[str, ...]
    views: tuple[str, ...]


def profile_path(root: Path, base: Path, value, key: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise WikiError(f'{key} должен быть непустым относительным путём')
    relative = Path(value)
    if relative.is_absolute() or WINDOWS_ABSOLUTE.match(value) or '..' in relative.parts:
        raise WikiError(f'{key} должен быть путём внутри проекта')
    path = base / relative
    if not is_within(path.resolve(strict=False), base.resolve()):
        raise WikiError(f'{key} выходит за границу своего корня через symlink')
    if not is_within(path.resolve(strict=False), root.resolve()):
        raise WikiError(f'{key} выходит за границу проекта через symlink')
    return path


def strings(values, key: str) -> tuple[str, ...]:
    if not isinstance(values, list) or not all(isinstance(item, str) and item.strip() for item in values):
        raise WikiError(f'{key} должен быть списком непустых строк')
    return tuple(values)


def read_profile(root: Path) -> dict:
    profile = root / PROFILE
    if not is_within(profile.resolve(strict=False), root.resolve()):
        raise WikiError(f'{PROFILE} выходит за границу проекта')
    if not profile.exists():
        return {}
    try:
        values = json.loads(profile.read_text(encoding='utf-8'))
    except (ValueError, OSError) as error:
        raise WikiError(f'неверный {PROFILE}: {error}') from error
    if not isinstance(values, dict):
        raise WikiError(f'{PROFILE}: ожидается JSON object')
    for key in sorted(set(values) & set(REMOVED)):
        raise WikiError(f'{PROFILE}: поле {key} удалено в 0.2.0: {REMOVED[key]}')
    unknown = sorted(set(values) - ALLOWED)
    if unknown:
        raise WikiError(f'{PROFILE}: неизвестные поля: ' + ', '.join(unknown))
    return values


def mapping(root: Path, knowledge: Path, values: dict, key: str, defaults: dict) -> dict:
    overrides = values.get(key, {})
    if not isinstance(overrides, dict):
        raise WikiError(f'{key}: ожидается JSON object')
    if key == 'documents':
        for name in REMOVED_DOCUMENTS:
            if name in overrides:
                raise WikiError(f'documents.{name} удалено в 0.2.0: имена схемы, индекса, глоссария '
                                'и журнала задаёт базовый набор')
    unknown = sorted(set(overrides) - set(defaults))
    if unknown:
        raise WikiError(f'{key}: неизвестные поля: ' + ', '.join(unknown))
    resolved = {}
    for name, default in defaults.items():
        value = overrides.get(name, default)
        if value is None and key == 'documents':
            resolved[name] = None
        else:
            resolved[name] = profile_path(root, knowledge, value, f'{key}.{name}')
    active = [path.resolve() for path in resolved.values() if path is not None]
    if len(active) != len(set(active)):
        raise WikiError(f'{key}: пути не должны совпадать')
    if key == 'layers':
        for index, first in enumerate(active):
            for second in active[index + 1:]:
                if is_within(first, second) or is_within(second, first):
                    raise WikiError('layers: каталоги не должны пересекаться')
    return resolved


def layout(root: Path) -> Layout:
    values = read_profile(root)
    corpus = profile_path(root, root, values.get('corpus_root', '.'), 'corpus_root')
    raw, knowledge = corpus / 'raw', corpus / 'knowledge'
    if not knowledge.is_dir():
        raise WikiError('не найден корень знаний: ' + relative_path(knowledge, root))
    for path in (raw, knowledge):
        if path.is_symlink():
            raise WikiError(f'{relative_path(path, root)} не должен быть symlink')
    spec = values.get('openspec_root')
    openspec = None if spec is None else profile_path(root, root, spec, 'openspec_root')
    if openspec is not None:
        if not openspec.is_dir():
            raise WikiError('подключённый каталог OpenSpec отсутствует: ' + relative_path(openspec, root))
        for other in (raw, knowledge):
            if (is_within(openspec.resolve(), other.resolve(strict=False)) or
                    is_within(other.resolve(strict=False), openspec.resolve())):
                raise WikiError('OpenSpec, raw и knowledge должны иметь отдельные корни')
    documents = mapping(root, knowledge, values, 'documents', DOCUMENT_DEFAULTS)
    layers = mapping(root, knowledge, values, 'layers', LAYER_DEFAULTS)
    pattern = values.get('decision_name_pattern', DECISION_NAME)
    if not isinstance(pattern, str) or not pattern:
        raise WikiError('decision_name_pattern должен быть непустой строкой')
    try:
        decision_pattern = re.compile(pattern)
    except re.error as error:
        raise WikiError(f'неверный decision_name_pattern: {error}') from error
    statuses = strings(values['decision_statuses'], 'decision_statuses') if 'decision_statuses' in values else DEFAULT_STATUSES
    views = strings(values['views'], 'views') if 'views' in values else DEFAULT_VIEWS
    return Layout(root, corpus, raw, knowledge, openspec, documents, layers,
                  decision_pattern, statuses, views)


def project_root(start: Path | None = None) -> Path:
    """Nearest project boundary: a Git checkout, the profile or an add-on manifest."""
    current = (start or Path.cwd()).absolute()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in ('.git', PROFILE, ADDON_MANIFEST)):
            return candidate
    raise WikiError('не найден корень проекта; запустите команду из проекта с wiki')
