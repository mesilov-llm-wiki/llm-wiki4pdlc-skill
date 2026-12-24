"""Shared fixtures: temporary projects with the base kit and the add-on.

The add-on never runs without llm-wiki-skill, so every test works in a
project where the base kit is installed by its own installer. The base kit
is taken from WIKI_BASE_KIT (a local checkout) or cloned once at
WIKI_BASE_REF into tests/.cache/. There is no fallback: without the base kit
the suite fails with an explicit message. Migration tests take the standalone
kit 0.1.0 the same way: WIKI_LEGACY_KIT or a clone of its tag.
"""
from __future__ import annotations

import atexit
import functools
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = 'https://github.com/mesilov-llm-wiki/llm-wiki-skill.git'
BASE_REF = os.environ.get('WIKI_BASE_REF') or 'v0.4.2'
LEGACY_URL = 'https://github.com/mesilov-llm-wiki/llm-wiki4pdlc-skill.git'
LEGACY_TAG = '0.1.0'
CACHE = ROOT / 'tests/.cache'
ADDON_INSTALLER = ROOT / 'scripts/install.py'
ADDON_SKILLS = ('wiki-audit', 'wiki-decide', 'wiki-pdlc')
BASE_SKILLS = ('wiki-ingest', 'wiki-lint', 'wiki-query', 'wiki-research', 'wiki-update')


@functools.lru_cache(maxsize=None)
def base_kit() -> Path:
    """Return a checkout of llm-wiki-skill; the tests never modify it."""
    local = os.environ.get('WIKI_BASE_KIT')
    if local:
        path = Path(local).resolve()
        if not (path / 'scripts/install.py').is_file():
            raise RuntimeError(f'WIKI_BASE_KIT не указывает на checkout llm-wiki-skill: {path}')
        return path
    path = CACHE / ('llm-wiki-skill-' + BASE_REF.replace('/', '-'))
    if (path / 'scripts/install.py').is_file():
        return path
    shutil.rmtree(path, ignore_errors=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(['git', 'clone', '--quiet', '--depth', '1', '--branch', BASE_REF,
                             BASE_URL, str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(path, ignore_errors=True)
        raise RuntimeError('Не удалось получить базовый набор llm-wiki-skill '
                           f'({BASE_REF}): {result.stderr.strip()}. Укажите локальный checkout '
                           'в WIKI_BASE_KIT.')
    return path


@functools.lru_cache(maxsize=None)
def legacy_kit() -> Path:
    """Return the sources of the standalone kit 0.1.0 for migration tests."""
    local = os.environ.get('WIKI_LEGACY_KIT')
    if local:
        path = Path(local).resolve()
        if not (path / 'bin/wiki/_kit.py').is_file():
            raise RuntimeError(f'WIKI_LEGACY_KIT не указывает на комплект 0.1.0: {path}')
        return path
    path = CACHE / ('llm-wiki4pdlc-skill-' + LEGACY_TAG)
    if (path / 'bin/wiki/_kit.py').is_file():
        return path
    shutil.rmtree(path, ignore_errors=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(['git', 'clone', '--quiet', '--depth', '1', '--branch', LEGACY_TAG,
                             LEGACY_URL, str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(path, ignore_errors=True)
        raise RuntimeError(f'Не удалось получить комплект {LEGACY_TAG}: {result.stderr.strip()}. '
                           'Укажите его checkout в WIKI_LEGACY_KIT.')
    return path


def run(*command, cwd=None, env=None, stdin=None) -> subprocess.CompletedProcess:
    return subprocess.run([str(part) for part in command], cwd=cwd, env=env, input=stdin,
                          capture_output=True, text=True, check=False)


def install_base(project: Path, *arguments: str) -> subprocess.CompletedProcess:
    return run(sys.executable, base_kit() / 'scripts/install.py', project, *arguments)


def install_addon(project: Path, *arguments: str, kit: Path = ROOT) -> subprocess.CompletedProcess:
    return run(sys.executable, kit / 'scripts/install.py', project, *arguments)


_TEMPLATES = None
# name -> (base installer arguments, add-on installer arguments or None)
_RECIPES = {
    'base': (('--init-wiki',), None),
    'base-claude': (('--init-wiki', '--agent', 'claude'), None),
    'bare': ((), ()),
    'corpus': (('--init-wiki',), ('--init-wiki',)),
    'corpus-claude': (('--init-wiki', '--agent', 'claude'), ('--init-wiki',)),
}


@functools.lru_cache(maxsize=None)
def template(name: str) -> Path:
    """Build a project once per test run; tests work on copies."""
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = Path(tempfile.mkdtemp(prefix='wiki-pdlc-tests-'))
        atexit.register(shutil.rmtree, _TEMPLATES, ignore_errors=True)
    base_arguments, addon_arguments = _RECIPES[name]
    project = _TEMPLATES / name
    project.mkdir()
    steps = [install_base(project, *base_arguments)]
    if addon_arguments is not None:
        steps.append(install_addon(project, *addon_arguments))
    for step in steps:
        if step.returncode != 0:
            raise RuntimeError(f'Шаблон {name} не собран: {step.stdout}{step.stderr}')
    return project


def copy_project(name: str, destination: Path) -> Path:
    shutil.copytree(template(name), destination, symlinks=True)
    return destination


def snapshot(root: Path) -> dict:
    """Describe every path below root: bytes and mode of files, targets of links."""
    result = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        if '__pycache__' in path.parts:
            continue
        if path.is_symlink():
            result[relative] = ('link', os.readlink(path))
        elif path.is_file():
            result[relative] = (path.read_bytes(), path.stat().st_mode & 0o777,
                                path.stat().st_mtime_ns)
        else:
            result[relative] = 'directory'
    return result


class ProjectTestCase(unittest.TestCase):
    """A temporary project built from a template; TEMPLATE=None gives an empty one."""

    TEMPLATE = 'corpus'

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.temporary = Path(self.temporary_directory.name).resolve()
        self.root = self.temporary / 'repository'
        if self.TEMPLATE is None:
            self.root.mkdir()
        else:
            copy_project(self.TEMPLATE, self.root)

    def write(self, relative_path: str, content: str) -> Path:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path

    def run_cli(self, command: str, *arguments: str, cwd=None, env=None) -> subprocess.CompletedProcess:
        """Run an add-on command installed in the project."""
        return run(sys.executable, self.root / 'bin/wiki-pdlc' / command, *arguments,
                   cwd=cwd or self.root, env=env)

    def run_base(self, command: str, *arguments: str, cwd=None) -> subprocess.CompletedProcess:
        """Run a base kit command installed in the project."""
        return run(sys.executable, self.root / 'bin/wiki' / command, *arguments,
                   cwd=cwd or self.root)


class PdlcCliTestCase(ProjectTestCase):
    """Both kits without a corpus: each test writes the pages it needs."""

    TEMPLATE = 'bare'

    def setUp(self):
        super().setUp()
        (self.root / '.git').mkdir()
        for directory in ('raw', 'knowledge', 'openspec'):
            (self.root / directory).mkdir()
        self.write('README.md', '# Проект\n')
        self.write('AGENTS.md', '# Инструкции\n')
