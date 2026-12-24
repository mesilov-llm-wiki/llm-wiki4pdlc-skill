"""The PDLC profile: layers, lenses, decision names, OpenSpec and removed 0.1.0 fields."""
import json
import os
import shutil
import sys

from tests.support import PdlcCliTestCase, run


class PdlcProfileTest(PdlcCliTestCase):
    def profile(self, **values):
        self.write('wiki.config.json', json.dumps(values))

    def resolved(self, expression):
        """Evaluate an expression over the layout with the installed add-on modules."""
        result = run(sys.executable, '-c',
                     'import json, sys; sys.dont_write_bytecode = True\n'
                     'from pathlib import Path\n'
                     'from _pdlc_profile import layout\n'
                     f'current = layout(Path.cwd())\nprint(json.dumps({expression}))',
                     cwd=self.root,
                     env={**os.environ, 'PYTHONPATH': str(self.root / 'bin/wiki-pdlc')})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def assert_profile_error(self, *fragments):
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        for fragment in fragments:
            self.assertIn(fragment, result.stderr)

    def test_default_lenses_without_materializing_pages(self):
        before = sorted(path.relative_to(self.root) for path in self.root.rglob('*'))
        self.assertEqual(self.resolved('current.views'), [
            'product', 'discovery', 'experience', 'engineering',
            'go-to-market', 'operations', 'measurement'])
        self.assertEqual(self.resolved('current.decision_statuses'),
                         ['proposed', 'accepted', 'rejected', 'superseded'])
        self.assertEqual(sorted(path.relative_to(self.root) for path in self.root.rglob('*')), before)

    def test_explicit_views_and_statuses_replace_defaults(self):
        for views in (['research', 'operations'], []):
            with self.subTest(views=views):
                self.profile(views=views, decision_statuses=['draft', 'final'])
                self.assertEqual(self.resolved('current.views'), views)
                self.assertEqual(self.resolved('current.decision_statuses'), ['draft', 'final'])

    def test_views_layer_is_configurable_and_counted_without_migration(self):
        self.profile(layers={'views': 'perspectives'})
        self.write('knowledge/perspectives/product/page.md', '# Product view\n')
        self.write('knowledge/perspectives/engineering/page.md', '# Engineering view\n')
        self.write('knowledge/operations/page.md', '# Legacy view\n')
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Представление product: 1', result.stdout)
        self.assertIn('Представление engineering: 1', result.stdout)
        self.assertIn('Представление operations: 1', result.stdout)
        self.assertNotIn('Представление perspectives:', result.stdout)
        self.assertFalse((self.root / 'knowledge/views').exists())

    def test_status_counts_default_nested_views(self):
        self.write('knowledge/views/discovery/page.md', '# Discovery view\n')
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Представление discovery: 1', result.stdout)
        self.assertNotIn('Представление views:', result.stdout)

    def test_status_does_not_count_layer_ancestors_as_views(self):
        self.profile(layers={'views': 'perspectives/lenses', 'domains': 'canonical/topics'})
        self.write('knowledge/perspectives/lenses/product/page.md', '# Product\n')
        self.write('knowledge/canonical/topics/demo/page.md', '# Topic\n')
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Представление product: 1', result.stdout)
        self.assertIn('Доменные страницы: 1', result.stdout)
        self.assertNotIn('Представление perspectives:', result.stdout)
        self.assertNotIn('Представление canonical:', result.stdout)

    def test_status_discovers_unconfigured_view_without_empty_directories(self):
        self.write('knowledge/operations/page.md', '# Operation\n')
        result = self.run_cli('status')
        self.assertEqual(result.returncode, 0)
        self.assertIn('Представление operations: 1', result.stdout)
        self.assertNotIn('Представление discovery:', result.stdout)

    def relocate(self):
        (self.root / 'docs/wiki').mkdir(parents=True)
        for name in ('raw', 'knowledge'):
            (self.root / name).rename(self.root / 'docs/wiki' / name)
        (self.root / 'planning').mkdir()
        (self.root / 'openspec').rename(self.root / 'planning/openspec')
        self.profile(corpus_root='docs/wiki', openspec_root='planning/openspec')

    def test_commands_follow_relocated_corpus(self):
        self.relocate()
        self.write('docs/wiki/knowledge/domains/topic/page.md', '# Topic\n')
        self.write('docs/wiki/knowledge/decisions/Bad.md', '# Bad\n')
        self.assertIn('Доменные страницы: 1', self.run_cli('status').stdout)
        result = self.run_cli('lint')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('docs/wiki/knowledge/decisions/Bad.md', result.stdout)

    def test_nested_cwd_finds_profile(self):
        self.relocate()
        self.write('docs/wiki/knowledge/domains/topic/page.md', '# Topic\n')
        result = self.run_cli('status', cwd=self.root / 'docs/wiki/knowledge')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Доменные страницы: 1', result.stdout)

    def test_nested_checkout_does_not_fall_back_to_parent_corpus(self):
        nested = self.root / 'nested'
        (nested / '.git').mkdir(parents=True)
        result = self.run_cli('status', cwd=nested)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('корень знаний', result.stderr)

    def test_default_profile_does_not_require_openspec(self):
        shutil.rmtree(self.root / 'openspec')
        for command in ('lint', 'status'):
            with self.subTest(command=command):
                result = self.run_cli(command)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.root / 'openspec').exists())
        self.assertIsNone(self.resolved('current.openspec and str(current.openspec)'))

    def test_missing_connected_openspec_blocks_every_command(self):
        self.profile(openspec_root='openspec')
        shutil.rmtree(self.root / 'openspec')
        for command, arguments in (('lint', ()), ('status', ()), ('trace', ('demo',))):
            with self.subTest(command=command):
                result = self.run_cli(command, *arguments)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('OpenSpec', result.stderr)

    def test_invalid_config_fails_without_fallback(self):
        for config in ('{', '[]', '{"unknown": "value"}', '{"corpus_root": 1}',
                       '{"openspec_root": ""}', '{"views": "product"}', '{"views": [""]}',
                       '{"decision_statuses": [1]}', '{"decision_name_pattern": "["}',
                       '{"layers": {"unknown": "topic"}}', '{"layers": {"domains": "/outside"}}',
                       '{"documents": {"synthesis": "../outside.md"}}',
                       '{"layers": {"views": "domains/nested"}}'):
            with self.subTest(config=config):
                self.write('wiki.config.json', config)
                self.assert_profile_error()

    def test_rejects_absolute_and_escaping_profile_paths(self):
        for key in ('corpus_root', 'openspec_root'):
            for value in (str(self.root), '../outside', 'C:\\outside'):
                with self.subTest(key=key, value=value):
                    self.profile(**{key: value})
                    self.assert_profile_error(key)

    def test_rejects_external_symlink_root_and_profile(self):
        outside = self.temporary / 'outside'
        outside.mkdir()
        (self.root / 'external').symlink_to(outside, target_is_directory=True)
        self.profile(corpus_root='external')
        self.assert_profile_error()
        (self.root / 'wiki.config.json').unlink()
        target = outside / 'config.json'
        target.write_text('{}')
        (self.root / 'wiki.config.json').symlink_to(target)
        self.assert_profile_error()

    def test_rejects_overlapping_openspec_and_corpus(self):
        for value in ('.', 'knowledge', 'knowledge/specs', 'raw'):
            with self.subTest(value=value):
                (self.root / value).mkdir(parents=True, exist_ok=True)
                self.profile(openspec_root=value)
                self.assert_profile_error('отдельные корни')

    def test_custom_decision_names_and_disabled_metapage(self):
        self.profile(decision_name_pattern=r'^ADR-[0-9]+[.]md$', documents={'synthesis': None})
        self.write('knowledge/decisions/ADR-001.md', '# Choice\n')
        result = self.run_cli('lint')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIsNone(self.resolved('current.documents["synthesis"]'))
        self.write('knowledge/decisions/bad.md', '# Bad\n')
        self.assertIn('E_DECISION_NAME', self.run_cli('lint').stdout)

    def test_fields_removed_in_0_2_0_name_their_replacement(self):
        cases = {
            'raw_root': ('docs/evidence', 'corpus_root'),
            'knowledge_root': ('docs/wiki', 'corpus_root'),
            'raw_categories': (['interviews'], 'raw/sources/'),
            'scan_files': (['README.md'], 'базовый набор'),
            'glossary_sort': ('unicode', 'базового набора'),
            'project_name': ('Lab', 'инструкции проекта'),
            'context': ('Demo', 'инструкции проекта'),
            'language': ('el', 'инструкции проекта'),
        }
        for key, (value, replacement) in cases.items():
            with self.subTest(key=key):
                self.profile(**{key: value})
                self.assert_profile_error(f'поле {key} удалено в 0.2.0', replacement)
        for name in ('schema', 'index', 'glossary', 'log'):
            with self.subTest(document=name):
                self.profile(documents={name: 'other.md'})
                self.assert_profile_error(f'documents.{name} удалено в 0.2.0')
