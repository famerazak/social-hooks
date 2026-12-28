from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'commit_snapshot.sh'


class CommitSnapshotTest(unittest.TestCase):
    def test_concurrent_commits(self):
        for conflict in (False, True):
            with self.subTest(conflict=conflict), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)

                def git(cwd, *args):
                    return subprocess.check_output(
                        ['git', '-C', str(cwd), *args], stderr=subprocess.STDOUT, text=True
                    ).strip()

                remote = root / 'remote.git'
                subprocess.run(['git', 'init', '--bare', '--initial-branch=main', str(remote)],
                               check=True, capture_output=True)
                first, second = root / 'first', root / 'second'
                git(root, 'clone', str(remote), str(first))
                git(first, 'config', 'user.name', 'Test')
                git(first, 'config', 'user.email', 'test@example.com')
                (first / 'data/notion').mkdir(parents=True)
                (first / 'data/notion/manifest.json').write_text('original\n')
                git(first, 'add', '.')
                git(first, 'commit', '-m', 'Initial snapshot')
                git(first, 'push', 'origin', 'main')
                git(root, 'clone', str(remote), str(second))
                git(second, 'config', 'user.name', 'Test')
                git(second, 'config', 'user.email', 'test@example.com')
                changed_path = 'data/notion/manifest.json' if conflict else 'README.md'
                (second / changed_path).write_text('concurrent change\n')
                git(second, 'add', '.')
                git(second, 'commit', '-m', 'Concurrent update')
                git(second, 'push', 'origin', 'main')
                remote_head = git(remote, 'rev-parse', 'main')
                (first / 'data/notion/manifest.json').write_text('refreshed\n')
                result = subprocess.run(['bash', str(SCRIPT)], cwd=first,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 1 if conflict else 0,
                                 result.stdout + result.stderr)
                if conflict:
                    self.assertEqual(git(remote, 'rev-parse', 'main'), remote_head)
                    self.assertFalse((first / '.git/rebase-merge').exists())
                else:
                    self.assertEqual(git(remote, 'show', 'main:README.md'), 'concurrent change')
                    self.assertEqual(git(remote, 'show', 'main:data/notion/manifest.json'), 'refreshed')
                    # A second unchanged invocation must not create another commit.
                    head = git(remote, 'rev-parse', 'main')
                    subprocess.run(['bash', str(SCRIPT)], cwd=first, check=True,
                                   capture_output=True)
                    self.assertEqual(git(remote, 'rev-parse', 'main'), head)
