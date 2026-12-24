"""Skills of the add-on: entry points, cross-skill references and the schema section."""
import json
import re
import unittest
from pathlib import Path

from tests.support import ADDON_SKILLS, BASE_SKILLS, ROOT, ProjectTestCase

LINK = re.compile(r'\[[^\]]*\]\(([^)\n]+)\)')


class SkillPackageTest(unittest.TestCase):
    def test_only_addon_skills_are_bundled(self):
        manifests = sorted(path.parent.name for path in (ROOT / 'skills').rglob('SKILL.md'))
        self.assertEqual(manifests, list(ADDON_SKILLS))
        self.assertEqual(sorted(path.name for path in (ROOT / 'skills').iterdir()),
                         list(ADDON_SKILLS))

    def test_entrypoints_have_valid_names_and_descriptions(self):
        for name in ADDON_SKILLS:
            with self.subTest(skill=name):
                folder = ROOT / 'skills' / name
                text = (folder / 'SKILL.md').read_text()
                match = re.match(r'^---\nname: ([a-z0-9-]+)\ndescription: ("[^\n]+")\nlicense: MIT\n---\n', text)
                self.assertIsNotNone(match)
                self.assertEqual(match[1], name)
                description = json.loads(match[2])
                self.assertLessEqual(len(description), 1024)
                self.assertTrue(description.startswith('Use when'))
                self.assertIn('$' + name, (folder / 'agents/openai.yaml').read_text())
                self.assertTrue((folder / 'LICENSE').is_file())

    def test_skills_read_the_base_contract_instead_of_copying_it(self):
        for name in ADDON_SKILLS:
            with self.subTest(skill=name):
                text = (ROOT / 'skills' / name / 'SKILL.md').read_text()
                self.assertIn('../wiki-query/references/contract.md', text)
        references = sorted(path.name for path in (ROOT / 'skills/wiki-pdlc/references').iterdir())
        self.assertEqual(references, ['pdlc.md', 'profile.md', 'traceability.md'])
        entry = (ROOT / 'skills/wiki-pdlc/SKILL.md').read_text()
        for name in ('wiki-query', 'wiki-ingest', 'wiki-research', 'wiki-update', 'wiki-lint'):
            self.assertIn(name, entry)

    def test_schema_section_names_the_entry_skill(self):
        section = (ROOT / 'templates/wiki/schema-section.md').read_text()
        self.assertEqual(section.splitlines()[0], '## Расширение PDLC')
        self.assertIn('wiki-pdlc', section)
        self.assertEqual(json.loads((ROOT / 'templates/wiki/wiki.config.json').read_text()),
                         {'openspec_root': None})
        self.assertEqual(sorted(path.name for path in (ROOT / 'templates/wiki').iterdir()),
                         ['schema-section.md', 'wiki.config.json'])

    def test_runtime_resources_do_not_embed_source_project_policy_or_paths(self):
        for directory in ('skills', 'bin', 'scripts', 'templates'):
            for path in (ROOT / directory).rglob('*'):
                if path.suffix not in ('.md', '.py', '.json', '.yaml'):
                    continue
                with self.subTest(path=path):
                    text = path.read_text().casefold()
                    self.assertNotIn('/users/mesilov', text)
                    self.assertNotIn('/home/', text)
                    self.assertNotIn('origin/dev', text)


class InstalledSkillsTest(ProjectTestCase):
    """Links to base skills resolve only in a project where both kits are installed."""

    TEMPLATE = 'corpus'

    def test_every_reference_in_addon_skills_resolves_in_the_project(self):
        skills = self.root / '.agents/skills'
        checked = 0
        for name in ADDON_SKILLS:
            for path in (skills / name).rglob('*.md'):
                for target in LINK.findall(path.read_text()):
                    with self.subTest(path=path.relative_to(self.root), target=target):
                        self.assertNotIn('://', target, 'references should be installed with the kits')
                        resolved = (path.parent / target.split('#')[0]).resolve()
                        self.assertTrue(resolved.is_relative_to(skills.resolve()))
                        self.assertTrue(resolved.exists(), target)
                        checked += 1
        self.assertGreater(checked, 5)

    def test_project_holds_base_and_addon_skills_and_nothing_else(self):
        installed = sorted(path.name for path in (self.root / '.agents/skills').iterdir())
        self.assertEqual(installed, sorted((*ADDON_SKILLS, *BASE_SKILLS)))
        self.assertFalse((self.root / '.agents/skills/pdlc-wiki-maintainer').exists())
