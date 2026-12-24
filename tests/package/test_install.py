"""Installer of the add-on: it needs the base kit and never touches its files."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tests.support import (ADDON_SKILLS, BASE_SKILLS, ROOT, ProjectTestCase, base_kit,
                           install_addon, run, snapshot)

MANIFEST = 'wiki-pdlc-version.json'
BASE_MANIFEST = 'skill-version.json'
SCHEMA_HEADING = '## Расширение PDLC'
ADDON_PREFIXES = ('bin/wiki-pdlc', '.agents/skills/wiki-audit', '.agents/skills/wiki-decide',
                  '.agents/skills/wiki-pdlc', '.claude/skills/wiki-audit',
                  '.claude/skills/wiki-decide', '.claude/skills/wiki-pdlc', MANIFEST)


def addon_path(relative: str) -> bool:
    return any(relative == prefix or relative.startswith(prefix + '/') for prefix in ADDON_PREFIXES)


class InstallCase(ProjectTestCase):
    TEMPLATE = 'base'

    def install(self, *arguments, kit=ROOT):
        return install_addon(self.root, *arguments, kit=kit)

    def copy_kit(self, name='relocated kit'):
        kit = self.temporary / name
        for directory in ('scripts', 'skills', 'bin', 'templates'):
            shutil.copytree(ROOT / directory, kit / directory,
                            ignore=shutil.ignore_patterns('__pycache__'))
        return kit

    def git(self, kit, *arguments):
        # The fixture must not depend on signing settings of the developer.
        result = run('git', '-C', kit, '-c', 'commit.gpgsign=false', '-c', 'tag.gpgsign=false',
                     *arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, kit, message):
        self.git(kit, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                 'commit', '-qm', message)

    def committed_kit(self):
        kit = self.copy_kit()
        self.git(kit, 'init', '-q')
        self.git(kit, 'add', '.')
        self.commit(kit, 'fixture')
        return kit

    def manifest(self):
        return json.loads((self.root / MANIFEST).read_text())

    def assert_refused(self, result, *fragments, before=None):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        for fragment in fragments:
            self.assertIn(fragment, result.stderr)
        if before is not None:
            self.assertEqual(snapshot(self.root), before)


class BaseRequirementTest(InstallCase):
    def test_project_without_base_kit_is_refused_before_any_write(self):
        empty = self.temporary / 'empty'
        empty.mkdir()
        for arguments in ((), ('--init-wiki',), ('--dry-run',)):
            with self.subTest(arguments=arguments):
                result = install_addon(empty, *arguments)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('llm-wiki-skill', result.stderr)
                self.assertIn('https://github.com/mesilov-llm-wiki/llm-wiki-skill', result.stderr)
                self.assertEqual(list(empty.iterdir()), [])

    def test_old_foreign_and_incomplete_base_kit_is_refused(self):
        path = self.root / BASE_MANIFEST
        original = json.loads(path.read_text())
        for change, fragment in (({'version': 'v0.4.1'}, 'ниже 0.4.2'),
                                 ({'version': 'v0.4.2-rc1'}, 'ниже 0.4.2'),
                                 ({'repository': 'someone/other-kit'}, 'someone/other-kit')):
            with self.subTest(change=change):
                path.write_text(json.dumps({**original, **change}))
                before = snapshot(self.root)
                self.assert_refused(self.install('--init-wiki'), fragment, before=before)
        path.write_text(json.dumps(original))
        (self.root / 'bin/wiki/_core.py').unlink()
        before = snapshot(self.root)
        self.assert_refused(self.install(), 'bin/wiki/_core.py', before=before)

    def test_newer_and_unversioned_base_kit_is_accepted(self):
        path = self.root / BASE_MANIFEST
        original = json.loads(path.read_text())
        for version, fragment in (('v0.5.0', 'v0.5.0'), ('v1.0.0', 'v1.0.0'), (None, 'неизвестна')):
            with self.subTest(version=version):
                path.write_text(json.dumps({**original, 'version': version}))
                result = self.install('--dry-run')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(fragment, result.stdout)

    def test_standalone_kit_0_1_0_is_refused_with_a_pointer_to_migration(self):
        path = self.root / BASE_MANIFEST
        original = json.loads(path.read_text())
        path.write_text(json.dumps({**original, 'repository': 'mesilov/pdlc-llm-wiki4sdlc-skill'}))
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), '0.1.0', '0.2.0', 'CHANGELOG.md',
                            before=before)

    def test_kit_checkout_is_not_a_target(self):
        kit = self.copy_kit()
        before = snapshot(kit)
        result = install_addon(kit, kit=kit)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('отдельный целевой проект', result.stderr)
        self.assertEqual(snapshot(kit), before)


class ManifestTest(InstallCase):
    def test_manifest_tracks_only_addon_files(self):
        base_before = (self.root / BASE_MANIFEST).read_bytes()
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.manifest()
        self.assertEqual(manifest['schema_version'], 1)
        self.assertEqual(manifest['repository'], 'mesilov-llm-wiki/llm-wiki4pdlc-skill')
        self.assertEqual(manifest['channel'], 'main')
        managed = manifest['files']
        self.assertEqual(manifest['modes'].keys(), managed.keys())
        for name in ('base.json', '_pdlc_kit.py', '_pdlc_update.py', 'update', 'trace', 'doctor'):
            self.assertIn(f'bin/wiki-pdlc/{name}', managed)
        self.assertEqual(sorted(path.split('/')[2] for path in managed if path.endswith('/SKILL.md')),
                         list(ADDON_SKILLS))
        for relative, digest in managed.items():
            self.assertTrue(addon_path(relative), relative)
            self.assertEqual(digest, hashlib.sha256((self.root / relative).read_bytes()).hexdigest())
            self.assertEqual(manifest['modes'][relative],
                             (self.root / relative).stat().st_mode & 0o7777)
            self.assertNotIn('__pycache__', relative)
        self.assertNotIn('wiki.config.json', managed)
        self.assertFalse(any(path.startswith(('raw/', 'knowledge/', 'bin/wiki/')) for path in managed))
        self.assertEqual((self.root / BASE_MANIFEST).read_bytes(), base_before)
        base_files = json.loads(base_before)['files']
        self.assertEqual(set(base_files) & set(managed), set())

    def test_channel_is_preserved_and_identical_reinstall_keeps_mtime(self):
        kit = self.copy_kit()
        result = self.install('--init-wiki', '--channel', 'release', kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.manifest()['channel'], 'release')
        before = snapshot(self.root)
        result = self.install('--init-wiki', kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Файлов: 0; ссылок: 0.', result.stdout)
        self.assertEqual(self.manifest()['channel'], 'release')
        self.assertEqual(snapshot(self.root), before)

    def test_gitless_kit_does_not_claim_an_ancestor_git_commit(self):
        kit = self.copy_kit()
        self.git(self.temporary, 'init', '-q')
        (self.temporary / 'unrelated.txt').write_text('unrelated\n')
        self.git(self.temporary, 'add', 'unrelated.txt')
        self.commit(self.temporary, 'unrelated')
        result = self.install(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.manifest()
        self.assertIsNone(manifest['commit'])
        self.assertIsNone(manifest['version'])
        self.assertFalse(manifest['source_dirty'])

    def test_clean_kit_records_commit_and_exact_release_tag(self):
        kit = self.committed_kit()
        self.git(kit, 'tag', 'v2.0.0')
        (kit / 'notes.txt').write_text('untracked project notes\n')
        result = self.install(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.manifest()
        self.assertEqual(manifest['commit'], self.git(kit, 'rev-parse', 'HEAD'))
        self.assertEqual(manifest['version'], 'v2.0.0')
        self.assertFalse(manifest['source_dirty'])

    def test_dirty_managed_source_has_unknown_commit(self):
        for change in ('edit', 'cache-word'):
            with self.subTest(change=change):
                kit = self.committed_kit() if change == 'edit' else self.temporary / 'relocated kit'
                if change == 'edit':
                    source = kit / 'skills/wiki-pdlc/SKILL.md'
                    source.write_text(source.read_text() + '\nLocal edit\n')
                else:
                    self.git(kit, 'checkout', '-q', '--', '.')
                    (kit / 'skills/wiki-pdlc/references/__pycache__-notes.md').write_text('resource\n')
                    shutil.rmtree(self.root)
                    shutil.copytree(self.temporary / 'pristine', self.root, symlinks=True)
                if change == 'edit':
                    shutil.copytree(self.root, self.temporary / 'pristine', symlinks=True)
                result = self.install(kit=kit)
                self.assertEqual(result.returncode, 0, result.stderr)
                manifest = self.manifest()
                self.assertIsNone(manifest['commit'])
                self.assertIsNone(manifest['version'])
                self.assertTrue(manifest['source_dirty'])

    def test_ignored_managed_resources_do_not_claim_clean_commit(self):
        kit = self.committed_kit()
        (kit / '.gitignore').write_text('*.bin\nignored-assets/\n__pycache__/\n*.pyc\n')
        self.git(kit, 'add', '.gitignore')
        self.commit(kit, 'ignore policy')
        resource = kit / 'skills/wiki-pdlc/references/ignored.bin'
        resource.write_bytes(b'local ignored resource\x00')
        folder = kit / 'skills/wiki-pdlc/references/ignored-assets'
        folder.mkdir()
        (folder / 'notes.md').write_text('local ignored directory resource\n')
        self.assertEqual(self.git(kit, 'status', '--porcelain'), '')
        result = self.install(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / '.agents/skills/wiki-pdlc/references/ignored.bin').read_bytes(),
                         resource.read_bytes())
        manifest = self.manifest()
        self.assertIsNone(manifest['commit'])
        self.assertTrue(manifest['source_dirty'])

    def test_ignored_python_caches_do_not_mark_source_dirty_or_get_installed(self):
        kit = self.committed_kit()
        (kit / '.gitignore').write_text('__pycache__/\n*.pyc\n')
        self.git(kit, 'add', '.gitignore')
        self.commit(kit, 'ignore caches')
        cache = kit / 'bin/wiki-pdlc/__pycache__'
        cache.mkdir()
        (cache / '_pdlc_kit.cpython.pyc').write_bytes(b'cache')
        (kit / 'skills/wiki-pdlc/cache.pyc').write_bytes(b'cache')
        result = self.install(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.manifest()
        self.assertEqual(manifest['commit'], self.git(kit, 'rev-parse', 'HEAD'))
        self.assertFalse(manifest['source_dirty'])
        self.assertFalse((self.root / 'bin/wiki-pdlc/__pycache__').exists())
        self.assertFalse((self.root / '.agents/skills/wiki-pdlc/cache.pyc').exists())

    def test_install_without_git_records_unknown_source_and_keeps_binary_and_modes(self):
        kit = self.copy_kit()
        binary = kit / 'skills/wiki-pdlc/references/resource.bin'
        binary.write_bytes(b'\x00\xff\x10\x80')
        binary.chmod(0o640)
        result = run(sys.executable, kit / 'scripts/install.py', self.root,
                     env=dict(os.environ, PATH=''))
        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.root / '.agents/skills/wiki-pdlc/references/resource.bin'
        self.assertEqual(installed.read_bytes(), binary.read_bytes())
        self.assertEqual(installed.stat().st_mode & 0o777, 0o640)
        for command in ('update', 'lint', 'status', 'trace', 'doctor'):
            self.assertTrue(os.access(self.root / 'bin/wiki-pdlc' / command, os.X_OK), command)
        self.assertIsNone(self.manifest()['commit'])

    def test_corrupt_manifest_blocks_install_before_writes(self):
        manifest = self.root / MANIFEST
        for content in ('not json', json.dumps({'schema_version': 99}),
                        json.dumps({'schema_version': 1, 'repository': 'owner/repo',
                                    'channel': 'main', 'commit': None, 'version': None,
                                    'source_dirty': False, 'files': {'../outside': '0' * 64}})):
            with self.subTest(content=content):
                manifest.write_text(content)
                before = snapshot(self.root)
                self.assert_refused(self.install('--init-wiki'), MANIFEST, before=before)

    def test_unsafe_or_mistyped_manifest_fields_are_rejected_before_writes(self):
        valid = {'schema_version': 1, 'repository': 'mesilov-llm-wiki/llm-wiki4pdlc-skill',
                 'channel': 'main', 'commit': None, 'version': None,
                 'source_dirty': False, 'files': {'bin/wiki-pdlc/lint': '0' * 64}}
        cases = [('schema_version', True), ('repository', 7), ('channel', 'dev'),
                 ('commit', 'v1.0.0'), ('version', 5), ('source_dirty', 'false'),
                 ('files', []), ('files', {'bin/wiki-pdlc/lint': 'bad hash'}),
                 ('files', {'wiki.config.json': '0' * 64}),
                 ('files', {'bin/wiki/lint': '0' * 64}),
                 ('files', {'.agents/skills/wiki-query/SKILL.md': '0' * 64}),
                 ('files', {'.agents/skills/other/SKILL.md': '0' * 64}),
                 ('files', {'bin/wiki-pdlc/../../outside': '0' * 64}),
                 ('files', {'bin/wiki-pdlc//lint': '0' * 64}),
                 ('files', {'bin/wiki-pdlc/__pycache__/cache.pyc': '0' * 64}),
                 ('modes', []), ('modes', {}),
                 ('modes', {'bin/wiki-pdlc/lint': True}),
                 ('modes', {'bin/wiki-pdlc/lint': -1}),
                 ('modes', {'bin/wiki-pdlc/lint': 0o10000}),
                 ('modes', {'bin/wiki-pdlc/other': 0o755})]
        manifest = self.root / MANIFEST
        for field, value in cases:
            with self.subTest(field=field, value=value):
                manifest.write_text(json.dumps(dict(valid, **{field: value})))
                before = snapshot(self.root)
                self.assert_refused(self.install('--init-wiki'), before=before)

    def test_foreign_and_stale_addon_manifest_is_refused(self):
        self.assertEqual(self.install().returncode, 0)
        manifest = self.manifest()
        path = self.root / MANIFEST
        path.write_text(json.dumps({**manifest, 'repository': 'someone/fork'}))
        before = snapshot(self.root)
        self.assert_refused(self.install(), 'другому repository', before=before)
        stale = {**manifest, 'files': {**manifest['files'], 'bin/wiki-pdlc/removed': '0' * 64},
                 'modes': {**manifest['modes'], 'bin/wiki-pdlc/removed': 0o755}}
        path.write_text(json.dumps(stale))
        before = snapshot(self.root)
        self.assert_refused(self.install(), 'bin/wiki-pdlc/update', before=before)

    def test_symlink_manifest_blocks_install_before_writes(self):
        outside = self.temporary / 'outside.json'
        outside.write_text('local file\n')
        (self.root / MANIFEST).symlink_to(outside)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'symlink', before=before)
        self.assertEqual(outside.read_text(), 'local file\n')


class KitIntegrityTest(InstallCase):
    def test_missing_bootstrap_helper_is_rejected_before_any_write(self):
        for helper in ('_pdlc_kit.py', '_pdlc_base.py'):
            with self.subTest(helper=helper):
                kit = self.copy_kit('kit without ' + helper)
                (kit / 'bin/wiki-pdlc' / helper).unlink()
                before = snapshot(self.root)
                self.assert_refused(self.install(kit=kit), 'Неполная надстройка', before=before)

    def test_symlink_bootstrap_helper_is_rejected_before_execution(self):
        kit = self.copy_kit()
        helper = kit / 'bin/wiki-pdlc/_pdlc_kit.py'
        outside = self.temporary / 'helper.py'
        outside.write_text("raise RuntimeError('must not execute')\n")
        helper.unlink()
        helper.symlink_to(outside)
        before = snapshot(self.root)
        result = self.install(kit=kit)
        self.assert_refused(result, 'symlink', before=before)
        self.assertNotIn('RuntimeError', result.stderr)

    def test_symlink_source_is_rejected_before_any_write(self):
        kit = self.copy_kit()
        original = kit / 'skills/wiki-pdlc/SKILL.md'
        outside = self.temporary / 'outside-source.md'
        outside.write_bytes(original.read_bytes())
        original.unlink()
        original.symlink_to(outside)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki', kit=kit), 'symlink', before=before)

    def test_incomplete_kit_is_rejected_before_any_write(self):
        kit = self.copy_kit('incomplete kit')
        before = snapshot(self.root)
        for name in ('bin/wiki-pdlc/base.json', 'bin/wiki-pdlc/_pdlc_fields.py',
                     'bin/wiki-pdlc/_pdlc_profile.py',
                     'bin/wiki-pdlc/_pdlc_trace.py', 'bin/wiki-pdlc/_pdlc_doctor.py',
                     'bin/wiki-pdlc/_pdlc_forge.py', 'bin/wiki-pdlc/_pdlc_update.py',
                     'bin/wiki-pdlc/lint', 'bin/wiki-pdlc/trace', 'bin/wiki-pdlc/doctor',
                     'bin/wiki-pdlc/update', 'skills/wiki-pdlc/SKILL.md',
                     'skills/wiki-decide/SKILL.md', 'skills/wiki-audit/LICENSE',
                     'skills/wiki-pdlc/references/pdlc.md',
                     'skills/wiki-pdlc/references/profile.md',
                     'skills/wiki-pdlc/references/traceability.md',
                     'templates/wiki/schema-section.md', 'templates/wiki/wiki.config.json'):
            with self.subTest(resource=name):
                path = kit / name
                original, mode = path.read_bytes(), path.stat().st_mode
                path.unlink()
                self.assert_refused(self.install('--init-wiki', kit=kit), 'Неполная надстройка',
                                    before=before)
                path.write_bytes(original)
                path.chmod(mode)

    def test_relocated_kit_has_no_source_checkout_dependency(self):
        kit = self.copy_kit()
        result = self.install('--init-wiki', kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        shutil.rmtree(kit)
        for command in ('lint', 'status'):
            result = self.run_cli(command)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_kit_ships_no_copy_of_the_base_kit(self):
        self.assertFalse((ROOT / 'bin/wiki').exists())
        self.assertEqual(sorted(path.name for path in (ROOT / 'skills').iterdir()),
                         list(ADDON_SKILLS))
        for name in BASE_SKILLS:
            self.assertFalse((ROOT / 'skills' / name).exists(), name)
        self.assertFalse((ROOT / 'templates/wiki/knowledge').exists())
        self.assertFalse((ROOT / 'templates/wiki/raw').exists())


class ProjectFilesTest(InstallCase):
    def test_dry_run_does_not_write(self):
        before = snapshot(self.root)
        result = self.install('--init-wiki', '--dry-run')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertIn('План: .agents/skills/wiki-pdlc/SKILL.md', result.stdout)
        self.assertIn('План: knowledge/SCHEMA.md', result.stdout)
        self.assertIn('План: wiki.config.json', result.stdout)
        self.assertIn('План: ' + MANIFEST, result.stdout)

    def test_install_adds_only_addon_paths_and_keeps_every_existing_file(self):
        before = snapshot(self.root)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        after = snapshot(self.root)
        for relative, state in before.items():
            self.assertEqual(after[relative], state, relative)
        added = set(after) - set(before)
        self.assertTrue(added)
        for relative in added:
            self.assertTrue(addon_path(relative), relative)
        self.assertIn('Файлы базового набора не изменены', result.stdout)
        # Without --init-wiki the corpus stays as it was and the installer says what is missing.
        self.assertFalse((self.root / 'wiki.config.json').exists())
        self.assertIn('нет раздела «Расширение PDLC»', result.stdout)
        self.assertIn('Рекомендуемая строка', result.stdout)
        self.assertFalse((self.root / 'AGENTS.md').exists())

    def test_init_wiki_adds_profile_and_one_schema_section(self):
        schema = self.root / 'knowledge/SCHEMA.md'
        original = schema.read_text()
        before = snapshot(self.root)
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        after = snapshot(self.root)
        changed = {relative for relative in before if after[relative] != before[relative]}
        self.assertEqual(changed, {'knowledge/SCHEMA.md'})
        text = schema.read_text()
        self.assertTrue(text.startswith(original.rstrip('\n') + '\n\n' + SCHEMA_HEADING + '\n'))
        self.assertEqual(text.splitlines().count(SCHEMA_HEADING), 1)
        self.assertIn('wiki-pdlc', text)
        self.assertEqual(json.loads((self.root / 'wiki.config.json').read_text()),
                         {'openspec_root': None})
        self.assertNotIn('нет раздела', result.stdout)
        for relative in set(after) - set(before):
            self.assertTrue(addon_path(relative) or relative == 'wiki.config.json', relative)
        # No stub pages: layers and meta pages appear with their first content.
        for name in ('domains', 'views', 'decisions', 'inbox', 'archive', 'synthesis.md',
                     'ASSUMPTIONS.md', 'OPEN-QUESTIONS.md'):
            self.assertFalse((self.root / 'knowledge' / name).exists(), name)
        again = snapshot(self.root)
        self.assertEqual(self.install('--init-wiki').returncode, 0)
        self.assertEqual(snapshot(self.root), again)

    def test_init_wiki_after_plain_install_adds_only_profile_and_section(self):
        self.assertEqual(self.install().returncode, 0)
        before = snapshot(self.root)
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        after = snapshot(self.root)
        self.assertEqual(set(after) - set(before), {'wiki.config.json'})
        self.assertEqual({name for name in before if after[name] != before[name]},
                         {'knowledge/SCHEMA.md'})

    def test_own_schema_section_and_profile_are_kept(self):
        schema = self.root / 'knowledge/SCHEMA.md'
        schema.write_text(schema.read_text() + '\n' + SCHEMA_HEADING + '\n\nСвои правила проекта.\n')
        profile = {'openspec_root': None, 'views': ['product']}
        (self.root / 'wiki.config.json').write_text(json.dumps(profile))
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('нет раздела', result.stdout)
        self.assertTrue(schema.read_text().endswith('Свои правила проекта.\n'))
        self.assertEqual(json.loads((self.root / 'wiki.config.json').read_text()), profile)
        before = snapshot(self.root)
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Профиль сохранён: wiki.config.json', result.stdout)
        self.assertEqual(snapshot(self.root), before)

    def test_profile_symlink_is_rejected_before_any_write(self):
        outside = self.temporary / 'profile.json'
        outside.write_text('{}')
        (self.root / 'wiki.config.json').symlink_to(outside)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'symlink', before=before)

    def test_conflict_refuses_entire_install_and_preserves_project(self):
        entry = self.root / 'bin/wiki-pdlc/lint'
        entry.parent.mkdir(parents=True)
        entry.write_text('local tool\n')
        (self.root / 'AGENTS.md').write_text('local policy\n')
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'Конфликт', before=before)

    def test_matching_file_with_different_mode_blocks_install_before_any_write(self):
        entry = self.root / 'bin/wiki-pdlc/status'
        entry.parent.mkdir(parents=True)
        entry.write_bytes((ROOT / 'bin/wiki-pdlc/status').read_bytes())
        entry.chmod(0o600)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'Конфликт', before=before)

    def test_refuses_symlink_destination_without_writing_outside(self):
        outside = self.temporary / 'outside'
        outside.mkdir()
        (self.root / '.agents/skills/wiki-pdlc').symlink_to(outside, target_is_directory=True)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'symlink', before=before)
        self.assertEqual(list(outside.iterdir()), [])

    def test_missing_project_directory_is_an_error(self):
        result = install_addon(self.temporary / 'missing')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse((self.temporary / 'missing').exists())


class CorpusRequirementTest(InstallCase):
    TEMPLATE = None

    def test_init_wiki_needs_the_corpus_of_the_base_kit(self):
        self.assertEqual(run(sys.executable, base_kit() / 'scripts/install.py',
                             self.root).returncode, 0)
        before = snapshot(self.root)
        self.assert_refused(self.install('--init-wiki'), 'knowledge/SCHEMA.md', '--init-wiki',
                            before=before)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / 'knowledge').exists())
        self.assertFalse((self.root / 'wiki.config.json').exists())


class ClaudeLinksTest(InstallCase):
    TEMPLATE = 'base-claude'

    def test_links_follow_the_choice_made_for_the_base_kit(self):
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('как у базового набора', result.stdout)
        for name in (*ADDON_SKILLS, *BASE_SKILLS):
            alias = self.root / '.claude/skills' / name
            self.assertTrue(alias.is_symlink(), name)
            self.assertFalse(Path(os.readlink(alias)).is_absolute(), name)
            self.assertEqual(alias.resolve(), (self.root / '.agents/skills' / name).resolve())
        before = snapshot(self.root)
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ссылок: 0', result.stdout)
        self.assertEqual(snapshot(self.root), before)

    def test_alias_conflict_is_rejected_before_canonical_copy(self):
        alias = self.root / '.claude/skills/wiki-decide'
        alias.mkdir()
        (alias / 'SKILL.md').write_text('local skill\n')
        before = snapshot(self.root)
        self.assert_refused(self.install(), 'Конфликт', '.claude/skills/wiki-decide', before=before)

    def test_foreign_alias_is_not_replaced(self):
        outside = self.temporary / 'outside'
        outside.mkdir()
        (self.root / '.claude/skills/wiki-pdlc').symlink_to(outside, target_is_directory=True)
        before = snapshot(self.root)
        self.assert_refused(self.install(), 'Конфликт', before=before)
        self.assertEqual(list(outside.iterdir()), [])


class CodexOnlyTest(InstallCase):
    def test_no_claude_links_without_the_base_ones(self):
        result = self.install('--init-wiki')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / '.claude').exists())
        self.assertIn('ссылок: 0', result.stdout)


class CombinedProjectTest(ProjectTestCase):
    """Acceptance: a new project with the base kit and the add-on."""

    TEMPLATE = 'corpus'

    def test_base_checks_find_nothing_in_a_new_combined_corpus(self):
        # The base doctor is left out: it checks the machine, not the corpus.
        expected = {
            'lint': ('--dry-run',), 'raw-lint': (), 'okf-lint': (), 'meta-lint': (),
            'find-orphans': (), 'status': (),
        }
        outputs = {}
        for command, arguments in expected.items():
            with self.subTest(command=command):
                result = self.run_base(command, *arguments)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                outputs[command] = result.stdout
        self.assertIn('0 блокирующих ошибок, 0 предупреждений', outputs['lint'])

    def test_addon_commands_work_without_openspec(self):
        lint = self.run_cli('lint')
        self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
        self.assertIn('0 блокирующих ошибок, 0 предупреждений', lint.stdout)
        status = self.run_cli('status')
        self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
        self.assertIn('Доменные страницы: 0', status.stdout)
        trace = self.run_cli('trace')
        self.assertEqual(trace.returncode, 2)
        self.assertIn('подключите OpenSpec', trace.stderr)
        self.assertFalse((self.root / 'openspec').exists())

    def test_doctor_is_executable_and_read_only(self):
        doctor = self.root / 'bin/wiki-pdlc/doctor'
        self.assertTrue(os.access(doctor, os.X_OK))
        before = snapshot(self.root)
        env = {**os.environ, 'HOME': str(self.temporary / 'empty-home'),
               'CODEX_HOME': str(self.temporary / 'empty-codex'),
               'XDG_CONFIG_HOME': str(self.temporary / 'empty-config'), 'PATH': ''}
        result = self.run_cli('doctor', '--json', env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['exit_code'], 0)
        checks = {check['id']: check for check in report['checks']}
        self.assertIn(checks['base.kit']['status'], ('ok', 'warning'))
        self.assertEqual(checks['schema.extension']['status'], 'ok')
        self.assertEqual(checks['profile']['status'], 'ok')
        self.assertEqual(checks['forge.target']['status'], 'warning')
        self.assertEqual(checks['forge.write']['status'], 'skipped')
        self.assertEqual(snapshot(self.root), before)

    def test_base_updater_does_not_claim_addon_files(self):
        script = (
            'import json, sys; sys.dont_write_bytecode = True\n'
            'from pathlib import Path\n'
            'from _kit import kit_files, managed_path, read_manifest\n'
            'from _update import update_plan\n'
            'root, kit = Path(sys.argv[1]), Path(sys.argv[2])\n'
            'changes, _ = update_plan(root, kit_files(kit), read_manifest(root), False)\n'
            'addon = json.loads((root / "wiki-pdlc-version.json").read_text())["files"]\n'
            'print(json.dumps({"changes": sorted(changes),\n'
            '                  "claimed": [name for name in addon if managed_path(name)]}))\n')
        result = run(sys.executable, '-c', script, self.root, base_kit(),
                     env={**os.environ, 'PYTHONPATH': str(self.root / 'bin/wiki')})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout), {'changes': [], 'claimed': []})

    def test_base_checks_accept_pdlc_pages_and_trace_maps(self):
        page = '---\ntype: {kind}\ndescription: {description}\n---\n'
        self.write('knowledge/domains/demo/requirements.md',
                   page.format(kind='requirement', description='Требования к доступу.') +
                   '# Требования к доступу\n\n### Requirement: [WK-R1] Доступ\n\n'
                   '#### Scenario: [WK-S1] Новый пользователь\n\nGiven приглашение\n'
                   'When принятие\nThen доступ\n')
        self.write('knowledge/decisions/2026-10-demo.md',
                   page.format(kind='decision', description='Решение о доступе.') +
                   '# Решение о доступе\n\nСтатус: proposed\n')
        self.write('openspec/changes/add-demo/specs/demo/spec.md',
                   '# Demo\n## ADDED Requirements\n### Requirement: [OS-R1] Доступ\n'
                   'The system SHALL grant access.\n#### Scenario: [OS-S1] Новый пользователь\n'
                   '- **GIVEN** приглашение\n- **WHEN** принятие\n- **THEN** доступ\n')
        self.write('knowledge/domains/demo/traceability.json', json.dumps({
            'version': 1, 'feature': 'demo', 'wiki_files': ['domains/demo/requirements.md'],
            'specs': [{'capability': 'demo', 'path': 'changes/add-demo/specs/demo/spec.md'}],
            'decisions': ['decisions/2026-10-demo.md'],
            'links': [{'requirement': 'OS-R1', 'scenario': 'OS-S1',
                       'wiki_requirements': ['WK-R1'], 'wiki_scenarios': ['WK-S1']}],
            'review': {'status': 'pending'}}))
        self.write('wiki.config.json', json.dumps({'openspec_root': 'openspec'}))
        index = self.root / 'knowledge/index.md'
        index.write_text(index.read_text() +
                         '\n* [Требования к доступу](domains/demo/requirements.md) — требования.\n'
                         '* [Решение о доступе](decisions/2026-10-demo.md) — решение.\n')
        for command, arguments, clean in (
                ('lint', ('--dry-run',), '0 блокирующих ошибок, 0 предупреждений'),
                ('okf-lint', (), '0 блокирующих ошибок, 0 предупреждений'),
                ('meta-lint', (), '0 блокирующих ошибок, 0 предупреждений'),
                ('find-orphans', (), 'Страницы-сироты: 0')):
            with self.subTest(command=command):
                result = self.run_base(command, *arguments)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(clean, result.stdout)
        trace = self.run_cli('trace', 'demo', '--json')
        self.assertEqual(trace.returncode, 0, trace.stdout + trace.stderr)
        coverage = json.loads(trace.stdout)['features'][0]['coverage']
        self.assertEqual(coverage['openspec_scenarios'], {'total': 1, 'linked': 1})
        lint = self.run_cli('lint')
        self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)

    def test_installed_trace_is_read_only_with_connected_openspec(self):
        (self.root / 'openspec').mkdir()
        (self.root / 'wiki.config.json').write_text(json.dumps({'openspec_root': 'openspec'}))
        before = snapshot(self.root)
        result = subprocess.run([str(self.root / 'bin/wiki-pdlc/trace'), '--json'],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['checked_maps'], 0)
        self.assertEqual(snapshot(self.root), before)
