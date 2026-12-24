"""Migration from the standalone kit 0.1.0: old kit removal and profile conversion."""
import hashlib
import json
import os
import shutil
import sys

from tests.support import (ADDON_SKILLS, BASE_SKILLS, ROOT, ProjectTestCase, base_kit,
                           install_addon, install_base, legacy_kit, run, snapshot)

LEGACY_REPOSITORY = 'mesilov/pdlc-llm-wiki4sdlc-skill'
OLD_SKILLS = ('wiki-audit', 'wiki-decide', 'wiki-ingest', 'wiki-lint', 'wiki-merge',
              'wiki-query', 'wiki-research', 'wiki-update')


class MigrateCase(ProjectTestCase):
    TEMPLATE = None

    def migrate(self, *arguments, root=None):
        return run(sys.executable, ROOT / 'scripts/migrate.py', root or self.root, *arguments)

    def legacy(self, files=None):
        """Write a minimal installation that looks like kit 0.1.0."""
        files = files or {
            'bin/wiki/lint': '#!/usr/bin/env python3\n',
            'bin/wiki/_core.py': '# old core\n',
            '.agents/skills/wiki-query/SKILL.md': '# old query\n',
            '.agents/skills/wiki-query/references/contract.md': '# old contract\n',
            '.agents/skills/wiki-merge/SKILL.md': '# old merge\n',
        }
        for relative, content in files.items():
            self.write(relative, content)
        manifest = {'schema_version': 1, 'repository': LEGACY_REPOSITORY, 'channel': 'main',
                    'commit': None, 'version': None, 'source_dirty': False,
                    'files': {name: hashlib.sha256(content.encode()).hexdigest()
                              for name, content in files.items()}}
        self.write('skill-version.json', json.dumps(manifest))
        (self.root / 'knowledge').mkdir(exist_ok=True)
        (self.root / 'raw').mkdir(exist_ok=True)
        return manifest

    def backup(self):
        folders = list((self.root / '.wiki-kit-backups').iterdir())
        self.assertEqual(len(folders), 1)
        return folders[0]


class LegacyKitRemovalTest(MigrateCase):
    def test_plan_writes_nothing(self):
        self.legacy()
        self.write('wiki.config.json', json.dumps({'language': 'ru', 'openspec_root': None}))
        before = snapshot(self.root)
        result = self.migrate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertIn('Ничего не записано', result.stdout)
        self.assertIn('План: удалить: bin/wiki/ — неизменённых файлов: 2', result.stdout)
        self.assertIn('--write', result.stdout)

    def test_unchanged_files_are_removed_and_edited_ones_are_kept_in_backup(self):
        self.legacy()
        self.write('bin/wiki/lint', '#!/usr/bin/env python3\n# local edit\n')
        self.write('bin/wiki/local-tool', 'project tool\n')
        self.write('knowledge/index.md', '# Знания\n')
        self.write('raw/sources/topic/2026-10-01-unit/README.md', '# Единица\n')
        corpus = {name: state for name, state in snapshot(self.root).items()
                  if name.startswith(('raw', 'knowledge'))}
        old_manifest = (self.root / 'skill-version.json').read_bytes()
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        backup = self.backup()
        self.assertEqual((backup / 'bin/wiki/lint').read_text(),
                         '#!/usr/bin/env python3\n# local edit\n')
        self.assertEqual((backup / 'skill-version.json').read_bytes(), old_manifest)
        self.assertFalse((backup / 'bin/wiki/_core.py').exists())
        self.assertFalse((self.root / 'skill-version.json').exists())
        self.assertFalse((self.root / '.agents').exists())
        self.assertEqual(sorted(path.name for path in (self.root / 'bin/wiki').iterdir()),
                         ['local-tool'])
        self.assertIn('Оставлен (не из комплекта): bin/wiki/local-tool', result.stdout)
        self.assertIn('Единицы raw в папках тем: 1', result.stdout)
        self.assertEqual({name: state for name, state in snapshot(self.root).items()
                          if name.startswith(('raw', 'knowledge'))}, corpus)

    def test_claude_links_of_old_skills_are_removed_and_foreign_ones_are_kept(self):
        self.legacy()
        links = self.root / '.claude/skills'
        links.mkdir(parents=True)
        for name in ('wiki-query', 'wiki-merge'):
            (links / name).symlink_to(f'../../.agents/skills/{name}', target_is_directory=True)
        (links / 'other').mkdir()
        (links / 'other/SKILL.md').write_text('project skill\n')
        outside = self.temporary / 'outside'
        outside.mkdir()
        (links / 'wiki-lint').symlink_to(outside, target_is_directory=True)
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(path.name for path in links.iterdir()), ['other', 'wiki-lint'])
        self.assertIn('--agent claude', result.stdout)

    def test_second_run_finds_nothing_to_do(self):
        self.legacy()
        self.assertEqual(self.migrate('--write').returncode, 0)
        before = snapshot(self.root)
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('не найден', result.stdout)
        self.assertEqual(snapshot(self.root), before)

    def test_manifest_of_another_kit_is_not_touched(self):
        manifest = self.legacy()
        (self.root / 'skill-version.json').write_text(
            json.dumps({**manifest, 'repository': 'mesilov/llm-wiki-skill'}))
        before = snapshot(self.root)
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('принадлежит другому набору', result.stdout)
        self.assertEqual(snapshot(self.root), before)

    def test_unsafe_manifest_and_symlinks_stop_before_any_write(self):
        manifest = self.legacy()
        path = self.root / 'skill-version.json'
        for name in ('knowledge/index.md', '../outside', 'bin/wiki/../../x', 'wiki.config.json',
                     '.agents/skills/other-skill/SKILL.md', '/etc/passwd'):
            with self.subTest(name=name):
                path.write_text(json.dumps({**manifest, 'files': {**manifest['files'], name: '0' * 64}}))
                before = snapshot(self.root)
                result = self.migrate('--write')
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('вне прежнего комплекта', result.stderr)
                self.assertEqual(snapshot(self.root), before)
        path.write_text(json.dumps(manifest))
        outside = self.temporary / 'outside.py'
        outside.write_text('# outside\n')
        (self.root / 'bin/wiki/_core.py').unlink()
        (self.root / 'bin/wiki/_core.py').symlink_to(outside)
        before = snapshot(self.root)
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('symlink', result.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(outside.read_text(), '# outside\n')

    def test_backup_symlink_and_kit_checkout_are_rejected(self):
        self.legacy()
        outside = self.temporary / 'outside'
        outside.mkdir()
        (self.root / '.wiki-kit-backups').symlink_to(outside, target_is_directory=True)
        before = snapshot(self.root)
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(list(outside.iterdir()), [])
        kit = self.temporary / 'kit'
        for directory in ('scripts', 'bin'):
            shutil.copytree(ROOT / directory, kit / directory,
                            ignore=shutil.ignore_patterns('__pycache__'))
        result = run(sys.executable, kit / 'scripts/migrate.py', kit, '--write')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('отдельного целевого проекта', result.stderr)


class ProfileConversionTest(MigrateCase):
    def convert(self, profile, code=0):
        shutil.rmtree(self.root / '.wiki-kit-backups', ignore_errors=True)
        path = self.write('wiki.config.json', json.dumps(profile))
        result = self.migrate('--write')
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(path.read_text()), result.stdout

    def test_removed_fields_are_dropped_and_reported(self):
        old = {'project_name': 'Lab', 'context': 'Demo', 'language': 'el',
               'glossary_sort': 'unicode', 'scan_files': ['README.md'],
               'raw_categories': ['sources', 'research'], 'openspec_root': None,
               'views': ['product'], 'layers': {'domains': 'topics'},
               'decision_statuses': ['draft', 'final']}
        new, output = self.convert(old)
        self.assertEqual(new, {'openspec_root': None, 'views': ['product'],
                               'layers': {'domains': 'topics'},
                               'decision_statuses': ['draft', 'final']})
        for name in ('project_name', 'context', 'language', 'glossary_sort', 'scan_files',
                     'raw_categories'):
            self.assertIn(f'{name} удалено', output)
        self.assertIn("project_name='Lab'", output)
        self.assertIn('AGENTS.md', output)
        self.assertEqual(json.loads((self.backup() / 'wiki.config.json').read_text()), old)

    def test_adjacent_roots_become_corpus_root(self):
        cases = (
            ({'raw_root': 'docs/wiki/raw', 'knowledge_root': 'docs/wiki/knowledge'},
             {'corpus_root': 'docs/wiki'}),
            ({'raw_root': 'raw', 'knowledge_root': 'knowledge'}, {}),
            ({'corpus_root': 'docs/wiki', 'knowledge_root': 'docs/wiki/knowledge'},
             {'corpus_root': 'docs/wiki'}),
            ({'corpus_root': 'docs/wiki', 'openspec_root': 'openspec'},
             {'corpus_root': 'docs/wiki', 'openspec_root': 'openspec'}),
        )
        for old, expected in cases:
            with self.subTest(old=old):
                new, _ = self.convert(old)
                self.assertEqual(new, expected)

    def test_separate_roots_need_a_manual_step_and_keep_the_profile(self):
        for old in ({'raw_root': 'docs/evidence', 'knowledge_root': 'docs/wiki'},
                    {'knowledge_root': 'docs/wiki'},
                    {'raw_root': 'evidence'}):
            with self.subTest(old=old):
                new, output = self.convert(old, code=1)
                self.assertEqual(new, old)
                self.assertIn('соседние', output)
                self.assertIn('не изменён, нужен ручной шаг', output)
                self.assertFalse((self.root / '.wiki-kit-backups').exists())

    def test_renamed_and_disabled_base_documents_are_reported(self):
        old = {'documents': {'glossary': 'terms.md', 'index': 'index.md', 'log': None,
                             'synthesis': None}}
        new, output = self.convert(old)
        self.assertEqual(new, {'documents': {'synthesis': None}})
        self.assertIn("knowledge/GLOSSARY.md; сейчас 'terms.md'", output)
        self.assertIn('knowledge/log.md; страница отключена', output)
        self.assertNotIn('documents.index: базовый набор ожидает', output)
        new, _ = self.convert({'documents': {'schema': 'SCHEMA.md'}})
        self.assertEqual(new, {})

    def test_custom_categories_and_unknown_fields_are_reported(self):
        new, output = self.convert({'raw_categories': ['interviews'], 'custom': 1})
        self.assertEqual(new, {'custom': 1})
        self.assertIn("raw_categories=['interviews']", output)
        self.assertIn('неизвестные поля останутся ошибкой профиля: custom', output)

    def test_current_profile_and_missing_profile_are_left_alone(self):
        new, output = self.convert({'openspec_root': None})
        self.assertIn('изменений нет', output)
        self.assertFalse((self.root / '.wiki-kit-backups').exists())
        (self.root / 'wiki.config.json').unlink()
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('wiki.config.json: нет', result.stdout)
        self.assertFalse((self.root / 'wiki.config.json').exists())

    def test_unreadable_profile_stops_before_the_kit_is_removed(self):
        self.legacy()
        for content in ('{broken', '[]'):
            with self.subTest(content=content):
                self.write('wiki.config.json', content)
                before = snapshot(self.root)
                result = self.migrate('--write')
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('wiki.config.json', result.stderr)
                self.assertEqual(snapshot(self.root), before)

    def test_stale_schema_lines_are_reported_without_changing_the_schema(self):
        schema = self.write('knowledge/SCHEMA.md', '# Схема\n\nДерево: `<raw_root>/<category>/<topic>/`.\n'
                            '\nСлои описаны ниже.\n\nЯвный `raw_categories` заменяет defaults.\n')
        before = schema.read_bytes()
        result = self.migrate('--write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('строки 3, 7', result.stdout)
        self.assertIn('схема имеет приоритет', result.stdout)
        self.assertEqual(schema.read_bytes(), before)


class RealKitMigrationTest(MigrateCase):
    """Acceptance: a project with kit 0.1.0 and topic folders becomes a clean add-on project."""

    def git(self, *arguments):
        result = run('git', '-C', self.root, '-c', 'commit.gpgsign=false',
                     '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *arguments)
        self.assertEqual(result.returncode, 0, result.stderr)

    def corpus(self):
        self.write('raw/sources/pricing/2026-10-01-vendor-page/README.md',
                   '---\ntype: Source material\ntitle: Страница цен\n'
                   'description: Снимок страницы цен на дату получения.\nsources:\n'
                   '  - id: vendor-pricing\n    resource: https://example.org/pricing\n---\n'
                   '# Страница цен\n\nПолучено 2026-10-01. Тариф Basic стоит 10 единиц.\n')
        self.write('raw/research/market/2026-10-02-competitors/README.md',
                   '---\ntype: Research\ntitle: Сравнение конкурентов\n'
                   'description: Сравнение цен по сохранённым источникам.\nsources:\n'
                   '  - id: vendor-pricing\n'
                   '    resource: ../../../sources/pricing/2026-10-01-vendor-page/README.md\n---\n'
                   '# Сравнение конкурентов\n\nИспользован [снимок]'
                   '(../../../sources/pricing/2026-10-01-vendor-page/README.md).\n')
        self.write('knowledge/domains/pricing/tariffs.md',
                   '# Тарифы\n\nТариф Basic стоит 10 единиц '
                   '([источник](../../../raw/sources/pricing/2026-10-01-vendor-page/README.md), '
                   '[исследование](../../../raw/research/market/2026-10-02-competitors/README.md)).\n')
        self.write('knowledge/decisions/2026-10-tariff.md',
                   '# Выбор тарифа\n\nСтатус: proposed\n\nОснование: [тарифы](../domains/pricing/tariffs.md).\n')
        index = self.root / 'knowledge/index.md'
        index.write_text(index.read_text() + '\n- [Тарифы](domains/pricing/tariffs.md) — цены.\n'
                         '- [Выбор тарифа](decisions/2026-10-tariff.md) — предложение.\n')

    def flatten_raw(self):
        """Step 6 of the guide: the base kit lifts units out of topic folders."""
        before = self.run_base('raw-lint')
        self.assertIn('E_RAW_LAYOUT raw/sources/pricing', before.stdout)
        moved = self.run_base('migrate', '--raw-layout', '--write')
        self.assertEqual(moved.returncode, 0, moved.stdout + moved.stderr)
        self.assertIn('Перенесено единиц: 2', moved.stdout)
        self.assertFalse((self.root / 'raw/sources/pricing').exists())
        self.assertFalse((self.root / 'raw/research/market').exists())
        page = (self.root / 'knowledge/domains/pricing/tariffs.md').read_text()
        self.assertIn('raw/sources/2026-10-01-vendor-page/README.md', page)
        self.assertIn('raw/research/2026-10-02-competitors/README.md', page)
        self.assertIn('../../sources/2026-10-01-vendor-page/README.md',
                      (self.root / 'raw/research/2026-10-02-competitors/README.md').read_text())
        after = self.run_base('raw-lint')
        self.assertNotIn('E_RAW_LAYOUT', after.stdout)
        self.assertIn('E_RAW_DATE raw/sources/2026-10-01-vendor-page/README.md', after.stdout)
        source = self.root / 'raw/sources/2026-10-01-vendor-page/README.md'
        source.write_text(source.read_text().replace(
            'type: Source material\n', 'type: Source material\nx-llmwiki-retrieved: "2026-10-01"\n'))
        for name in ('README.md', 'sources/README.md', 'research/README.md'):
            shutil.copyfile(base_kit() / 'templates/wiki/raw' / name, self.root / 'raw' / name)

    def test_guide_steps_lead_to_a_project_without_errors(self):
        installed = run(sys.executable, legacy_kit() / 'scripts/install.py', self.root,
                        '--init-wiki', '--claude')
        self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
        self.assertEqual(json.loads((self.root / 'skill-version.json').read_text())['repository'],
                         LEGACY_REPOSITORY)
        self.corpus()
        edited = self.root / 'bin/wiki/status'
        edited.write_text(edited.read_text() + '# local edit\n')
        local = edited.read_text()
        self.git('init', '-q')
        self.git('add', '-A')
        self.git('commit', '-qm', 'corpus on kit 0.1.0')

        # The add-on and the base kit refuse to install over the old kit.
        self.assertEqual(install_addon(self.root).returncode, 2)
        self.assertNotEqual(install_base(self.root).returncode, 0)

        corpus = {name: state for name, state in snapshot(self.root).items()
                  if name.startswith(('raw', 'knowledge'))}
        before = snapshot(self.root)
        plan = self.migrate()
        self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertIn('Единицы raw в папках тем: 2', plan.stdout)
        self.assertIn('bin/wiki/migrate --raw-layout --write', plan.stdout)
        self.assertIn('knowledge/SCHEMA.md описывает прежнюю раскладку', plan.stdout)

        written = self.migrate('--write')
        self.assertEqual(written.returncode, 0, written.stdout + written.stderr)
        self.assertEqual((self.backup() / 'bin/wiki/status').read_text(), local)
        self.assertEqual(json.loads((self.root / 'wiki.config.json').read_text()),
                         {'openspec_root': None})
        self.assertIn('raw_categories', (self.backup() / 'wiki.config.json').read_text())
        self.assertFalse((self.root / '.claude').exists())
        self.assertEqual({name: state for name, state in snapshot(self.root).items()
                          if name.startswith(('raw', 'knowledge'))}, corpus)

        base = install_base(self.root, '--agent', 'claude')
        self.assertEqual(base.returncode, 0, base.stdout + base.stderr)
        addon = install_addon(self.root, '--init-wiki')
        self.assertEqual(addon.returncode, 0, addon.stdout + addon.stderr)
        self.assertIn('Профиль сохранён', addon.stdout)
        self.assertEqual(sorted(path.name for path in (self.root / '.claude/skills').iterdir()),
                         sorted((*ADDON_SKILLS, *BASE_SKILLS)))
        self.git('add', '-A')
        self.git('commit', '-qm', 'kits')

        self.flatten_raw()
        migrated = self.run_base('migrate', '--raw', '--write')
        self.assertEqual(migrated.returncode, 0, migrated.stdout + migrated.stderr)
        for command, arguments in (('lint', ('--dry-run',)), ('raw-lint', ()), ('okf-lint', ()),
                                   ('meta-lint', ()), ('find-orphans', ())):
            with self.subTest(command=command):
                result = self.run_base(command, *arguments)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn('ОШИБКА', result.stdout)
        self.assertIn("'errors': 0", self.run_base('raw-lint').stdout)
        lint = self.run_cli('lint')
        self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
        self.assertIn('0 блокирующих ошибок', lint.stdout)
        env = {**os.environ, 'HOME': str(self.temporary / 'home'), 'PATH': os.environ.get('PATH', '')}
        doctor = self.run_cli('doctor', '--json', env=env)
        checks = {check['id']: check['status'] for check in json.loads(doctor.stdout)['checks']}
        self.assertEqual(checks['profile'], 'ok')
        self.assertEqual(checks['schema.extension'], 'ok')
        self.assertNotIn('error', checks.values())
