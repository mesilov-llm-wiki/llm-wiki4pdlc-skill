"""Read-only checks of what the add-on owns: decisions, domains, lenses, trace maps.

Links, the glossary, the log, raw units and OKF metadata are checked by the
base kit commands in bin/wiki/.
"""
from __future__ import annotations

import sys
from pathlib import Path

from _pdlc_profile import WikiError, core, is_within, layout, project_root, relative_path

Finding = core.Finding
without_code_lines = core.without_code_lines
BASE_CHECKS = ('Ссылки, глоссарий, журнал, raw и метаданные проверяют команды базового набора: '
               'bin/wiki/lint, raw-lint, okf-lint, meta-lint.')


def decision_findings(root: Path) -> list:
    current = layout(root)
    decisions = current.layers['decisions']
    if not decisions.is_dir():
        return []
    return [Finding('error', 'E_DECISION_NAME', path,
                    f'имя решения должно соответствовать {current.decision_pattern.pattern}')
            for path in sorted(decisions.rglob('*.md'))
            if not current.decision_pattern.fullmatch(path.name)]


def first_h1(path: Path) -> str | None:
    for line in without_code_lines(path.read_text(encoding='utf-8')):
        if line.startswith('# '):
            return ' '.join(line[2:].split()).casefold()
    return None


def duplicate_h1_findings(root: Path) -> list:
    domains = layout(root).layers['domains']
    if not domains.is_dir():
        return []
    grouped: dict[tuple[str, str], list[Path]] = {}
    for path in sorted(domains.rglob('*.md')):
        relative = path.relative_to(domains)
        if len(relative.parts) < 2 or not is_within(path.resolve(strict=False), root.resolve()):
            continue
        title = first_h1(path)
        if title:
            grouped.setdefault((relative.parts[0], title), []).append(path)
    findings = []
    for (_, title), paths in sorted(grouped.items()):
        if len(paths) > 1:
            names = ', '.join(relative_path(path, root) for path in paths)
            findings.extend(Finding('error', 'E_DOMAIN_H1_DUPLICATE', path,
                                    f'дублирующий H1 «{title}» внутри одного домена: {names}')
                            for path in paths)
    return findings


def lint_findings(root: Path) -> list:
    from _pdlc_trace import trace_findings

    findings = decision_findings(root) + duplicate_h1_findings(root) + trace_findings(root)
    return sorted(findings, key=lambda finding: finding.sort_key(root))


def count_markdown(directory: Path) -> int:
    return sum(1 for path in directory.rglob('*.md') if path.is_file()) if directory.is_dir() else 0


def status(root: Path) -> list[tuple[str, int]]:
    current = layout(root)
    sections = [('Доменные страницы', count_markdown(current.layers['domains']))]
    # Lenses live below the views layer; top-level directories that are not
    # layers are lenses of the layout that preceded it.
    counts: dict[str, int] = {}
    directories = list(current.knowledge.iterdir())
    layers = [path.resolve() for path in current.layers.values()]
    if current.layers['views'].is_dir():
        directories.extend(current.layers['views'].iterdir())
    for directory in directories:
        resolved = directory.resolve()
        if (directory.is_dir() and is_within(resolved, root.resolve())
                and not any(is_within(layer, resolved) for layer in layers)):
            counts[directory.name] = counts.get(directory.name, 0) + count_markdown(directory)
    sections.extend((f'Представление {name}', count) for name, count in sorted(counts.items()))
    sections.extend([('Решения', count_markdown(current.layers['decisions'])),
                     ('Страницы входящих идей', count_markdown(current.layers['inbox']))])
    return sections


def usage(command: str, arguments: list[str], text: str) -> int | None:
    if arguments in (['--help'], ['-h']):
        print(f'Использование: bin/wiki-pdlc/{command}')
        print(text)
        return 0
    if arguments:
        print(f'Использование: bin/wiki-pdlc/{command}', file=sys.stderr)
        return 2
    return None


def main_lint() -> int:
    code = usage('lint', sys.argv[1:], 'Проверка имён решений, заголовков доменов и карт трассировки без записи. '
                 + BASE_CHECKS)
    if code is not None:
        return code
    try:
        root = project_root()
        findings = lint_findings(root)
    except (OSError, UnicodeError, WikiError) as error:
        print(f'Ошибка wiki-pdlc: {error}', file=sys.stderr)
        return 2
    errors = [finding for finding in findings if finding.severity == 'error']
    warnings = [finding for finding in findings if finding.severity == 'warning']
    print(f'Ошибки: {len(errors)}')
    for finding in errors:
        print(finding.render(root))
    print(f'Предупреждения: {len(warnings)}')
    for finding in warnings:
        print(finding.render(root))
    print(f'Итог: {len(errors)} блокирующих ошибок, {len(warnings)} предупреждений.')
    print(BASE_CHECKS)
    return 1 if errors else 0


def main_status() -> int:
    code = usage('status', sys.argv[1:], 'Счётчики слоёв PDLC. Счётчики корпуса, ссылок и сирот — bin/wiki/status.')
    if code is not None:
        return code
    try:
        root = project_root()
        values = status(root)
    except (OSError, UnicodeError, WikiError) as error:
        print(f'Ошибка wiki-pdlc: {error}', file=sys.stderr)
        return 2
    print('Слои PDLC')
    for label, value in values:
        print(f'{label}: {value}')
    return 0
