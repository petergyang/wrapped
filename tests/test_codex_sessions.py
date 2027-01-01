import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from skills.wrapped.scripts import sessions


class CodexSessionsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.active = Path(tmp.name) / 'sessions' / '2025' / '02' / '03'
        self.archive = Path(tmp.name) / 'archived_sessions'
        self.active.mkdir(parents=True)
        self.archive.mkdir()
        home = patch.object(sessions, 'CODEX_DIR', tmp.name)
        home.start()
        self.addCleanup(home.stop)

    def test_discover_both_formats_in_both_folders(self):
        logs = [folder / ('chat' + suffix) for folder in (self.active, self.archive)
                for suffix in ('.jsonl', '.jsonl.zst')]
        for path in logs:
            path.touch()
        (self.active / 'chat.jsonl.zst.tmp').touch()
        self.assertCountEqual(sessions.codex_files(), [str(path) for path in logs])

    def test_count_compressed_chat_once_even_if_plain_copy_exists(self):
        try:
            from compression.zstd import compress
        except ImportError:
            if not shutil.which('zstd'):
                self.skipTest('requires Python 3.14+ or zstd')

            def compress(data):
                return subprocess.run(['zstd', '-qc'], input=data, stdout=subprocess.PIPE, check=True).stdout

        def log(sid):
            meta = {'type': 'session_meta', 'payload': {'id': sid}}
            msg = {'type': 'response_item', 'timestamp': '2025-02-03T12:00:00Z',
                   'payload': {'role': 'user', 'content': [{'type': 'input_text', 'text': sid}]}}
            return b''.join((json.dumps(row, separators=(',', ':')) + '\n').encode() for row in (meta, msg))

        (self.active / 'older.jsonl.zst').write_bytes(compress(log('older')))
        (self.active / 'recent.jsonl').write_bytes(log('recent'))
        (self.active / 'recent.jsonl.zst').write_bytes(compress(log('recent')))
        (self.archive / 'archived.jsonl.zst').write_bytes(compress(log('archived')))
        reader = sessions.Reader(sessions.month_start(2025, 2), sessions.month_start(2025, 3))
        reader.typed = []
        reader.codex()
        self.assertCountEqual([row[-1] for row in reader.typed], ['older', 'recent', 'archived'])
