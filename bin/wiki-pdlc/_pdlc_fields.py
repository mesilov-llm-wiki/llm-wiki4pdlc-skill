"""Names of profile fields; importable without the base kit.

The migration from 0.1.0 runs before the base kit is installed, so the list
of removed fields lives apart from _pdlc_profile.py, which needs bin/wiki/.
"""
from __future__ import annotations

PROFILE = 'wiki.config.json'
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
# Pages that now belong to the base kit, with the names it expects.
REMOVED_DOCUMENTS = {'schema': 'SCHEMA.md', 'index': 'index.md',
                     'glossary': 'GLOSSARY.md', 'log': 'log.md'}
