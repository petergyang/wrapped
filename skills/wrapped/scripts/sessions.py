#!/usr/bin/env python3
"""Count what you did with your AI tools in a period, from the logs on this computer.

Reads local logs read-only from:
  - Claude Code (~/.claude/projects, then history.jsonl for chats it already deleted)
  - Codex / ChatGPT (~/.codex/sessions, archived_sessions, then history.jsonl for chats no longer there)
  - Antigravity app, IDE and CLI (~/.gemini/antigravity*/brain/*/.system_generated/logs/transcript.jsonl)
  - Gemini CLI (~/.gemini/tmp/*/chats/*.json and *.jsonl, then logs.json for chats it already deleted)

Also discovers local memory and instruction files during --detect so onboarding can show
what is installed on this computer. Nothing leaves the machine.

Every run saves a small summary of each month it reads to ~/.config/wrapped/history/sessions/,
so a month stays countable after an agent deletes its logs (Claude Code and Gemini CLI delete
them after 30 days by default). Saved months are split by project folder and hold counts,
folder names, skill names, model names, random session IDs and short phrases (2 to 6 words)
you typed 3+ times. Never full prompts.

  sessions.py --detect                 what AI tools, logs, memories and plans are on this computer
  sessions.py --period 2026-12         one month (month to date if it is this month)
  sessions.py --period 2026            one year (year to date if it is this year)
  sessions.py --period 2026 --git      also count your git commits in the repos you worked in
  sessions.py --period 2026 --skip-projects family,taxes
                                       leave these folders out
  sessions.py --period 2026 --timezone America/Los_Angeles
                                       count days and hours in this time zone. Without the flag it uses
                                       "Time zone:" in ~/.config/wrapped/config.md, then this computer's.
  sessions.py --period 2026 --count "too long|shorter" --count "ship it"
                                       only count your messages that contain these words (| means or)
  sessions.py --period 2026 --messages <file>
                                       also write your messages to a file to read and search
  sessions.py --from <file> --count "slop"
                                       count words in that file, without reading the logs again
  sessions.py --period 2026 --chats <file>
                                       also list your biggest chats, and a sample of the rest, to label by topic
  sessions.py --themes <chats file> <labels file>
                                       add up messages per theme. Labels: one "number<TAB>theme" line per chat
"""
import argparse, collections, concurrent.futures, datetime as dt, glob, json, os, re, subprocess, sys

HOME = os.path.expanduser('~')
CLAUDE_DIR = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(HOME, '.claude')
CODEX_DIR = os.environ.get('CODEX_HOME') or os.path.join(HOME, '.codex')
GEMINI_DIR = os.environ.get('GEMINI_HOME') or os.path.join(HOME, '.gemini')
ANTIGRAVITY_DIRS = [os.environ['ANTIGRAVITY_HOME']] if os.environ.get('ANTIGRAVITY_HOME') else [
    os.path.join(GEMINI_DIR, d) for d in ('antigravity', 'antigravity-ide', 'antigravity-cli')]
STATE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(HOME, '.config'), 'wrapped')
SNAP_DIR = os.path.join(STATE, 'history', 'sessions')
TZ = None  # home time zone, set in main(). None means this computer's time zone.

BUILTIN_CMDS = {
    'clear', 'compact', 'model', 'config', 'help', 'login', 'logout', 'resume', 'mcp', 'init', 'cost',
    'status', 'exit', 'permissions', 'context', 'agents', 'plugin', 'plugins', 'hooks', 'memory', 'doctor',
    'add-dir', 'bug', 'feedback', 'vim', 'terminal-setup', 'ide', 'export', 'rewind', 'fast', 'effort',
    'output-style', 'statusline', 'usage', 'upgrade', 'release-notes', 'theme', 'privacy-settings', 'todos',
    'loop', 'schedule', 'review', 'security-review', 'skills', 'tasks', 'btw', 'insights',
    'goal', 'browser', 'plan', 'grill-me', 'teamwork', 'learn', 'boost', 'swarm',
    'quit', 'new', 'reset', 'continue', 'branch', 'fork', 'rename', 'color', 'copy', 'diff', 'files', 'settings', 'stats',
    'install', 'install-github-app', 'install-slack-app', 'keybindings', 'remote-control', 'rc', 'remote-env', 'sandbox',
    'chrome', 'desktop', 'mobile', 'voice', 'allowed-tools', 'reload-plugins', 'extra-usage', 'bashes', 'pr-comments',
    'rate-limit-options', 'permission-mode', 'update', 'auto-mode-setup',
}
TEMP_DIRS = ('/tmp/', '/private/tmp/', '/var/folders/', '/private/var/folders/')  # test runs and scripted agents
NO_PROJECT = 'Chats without a project'
# folders the Codex and Claude apps make for a chat that has no project, often named after its first message
NO_PROJECT_RE = re.compile(r'/Documents/Codex/\d{4}-\d\d-\d\d/|/Claude/(?:scratch-workspaces|local-agent-mode-sessions)/')
WORKERS = 4  # logs read at the same time
SMALL = 100_000_000  # bytes. Below this, one process is as fast.
CHATS_SHARE, CHATS_TOP, CHATS_SAMPLE = .8, 200, 40  # --chats lists the biggest chats, then samples the rest
TOP = {'skills': 15, 'projects': 40, 'models': 6, 'phrases': 25}
SKILL_PATH_RE = re.compile(r'/skills/([\w-]+)/SKILL\.md$')
USER_REQ_RE = re.compile(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', re.S)
LONG = 100  # words. Longer messages are mostly pasted text, so --count reports them separately.
PASTE_RE = re.compile(r'<pasted_content\b.*?</pasted_content[^>]*>', re.S)
CUT = 4000  # characters kept of each message in the --messages file
PASTED = ' [pasted text] '
PASTE_MARK_RE = re.compile(r'\[(?:Pasted text|\.\.\.Truncated text) #\d+[^\]]*\]')  # how history.jsonl shows pasted text
# notes the app adds to a message you typed
APP_NOTE_RE = re.compile(r'<(system-reminder|artifact-view-context|widget_context_hint)\b[^>]*>.*?</\1\b[^>]*>', re.S)
SLASH_RE = re.compile(r'^/([\w:.-]+)(?:\s|$)')
AUTOMATED = ('Automation: ', 'Background (from the session that started this one)', 'Task (from the session that started this one)')  # scheduled runs and briefs written by an AI
CODEX_PREAMBLE = ('# Files mentioned by the user', '# Files pasted by the user', '# In app browser')


def local(ts):
    """ISO timestamp or epoch ms/s -> local datetime."""
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        try:
            sec = ts / 1000.0 if ts > 1e12 else float(ts)
            return dt.datetime.fromtimestamp(sec).astimezone(TZ)
        except Exception:
            return None
    try:
        return dt.datetime.fromisoformat(str(ts).replace('Z', '+00:00')).astimezone(TZ)
    except Exception:
        return None


def month_start(y, m):
    """Midnight on the 1st, in the home time zone."""
    d = dt.datetime(y, m, 1)
    return d.replace(tzinfo=TZ) if TZ else d.astimezone()


def computer_timezone():
    """This computer's time zone name, such as America/Los_Angeles, or None if it can't be read."""
    name = os.environ.get('TZ') or os.path.realpath('/etc/localtime').partition('zoneinfo/')[2]
    return name or None


def saved_timezone():
    try:
        with open(os.path.join(STATE, 'config.md'), encoding='utf-8') as fh:
            m = re.search(r'^Time zone:[ \t]*(\S+)', fh.read(), re.M | re.I)
            return m.group(1) if m else None
    except OSError:
        return None


def load_timezone(name):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        sys.exit('unknown time zone "%s": use a name like America/Los_Angeles' % name)


def phrase(text):
    t = re.sub(r'[^\w\s\'’-]', ' ', text.lower()).split()
    return ' '.join(t) if 2 <= len(t) <= 6 else None


def short_path(p):
    """Replace HOME with ~ for readable output."""
    if p and p.startswith(HOME):
        return '~' + p[len(HOME):]
    return p


def infer_project_from_command(cmd):
    """The first project folder named in a shell command. Stops at spaces, quotes and shell operators."""
    m = re.search(
        r'(?:~|\$HOME|/Users/[\w.-]+|/home/[\w.-]+)/(?:[\w.@+-]+/)*?(?:Projects|projects|Code|code|repos|src|workspace|dev)/([\w.@+-]+)', cmd or '')
    return m.group(1) if m else None


def infer_project_from_path(p):
    """Infer a stable project folder name from a file or directory path."""
    if not p or not isinstance(p, str):
        return None
    p = p.strip().strip('"\'').rstrip()
    if p.startswith(TEMP_DIRS):
        return None
    if NO_PROJECT_RE.search(p):
        return NO_PROJECT
    m = re.search(r'/(?:Projects|projects|Code|code|repos|src|workspace|dev)/([^/]+)', p)
    if m:
        return m.group(1)
    if os.path.isdir(p):
        return proj(p)
    parent = os.path.dirname(p.rstrip('/'))
    if parent and parent not in ('/', HOME, os.path.join(HOME, 'Desktop'), os.path.join(HOME, 'Documents')):
        return proj(parent)
    return None


def infer_repo_root_from_path(p):
    if not p or not isinstance(p, str) or p.startswith(TEMP_DIRS):
        return None
    m = re.search(r'^(.*?/(?:Projects|projects|Code|code|repos|src|workspace|dev)/[^/]+)', p)
    if m and os.path.isdir(m.group(1)):
        return m.group(1)
    if os.path.isdir(p):
        return p
    parent = os.path.dirname(p)
    if parent and os.path.isdir(parent):
        return parent
    return None


# ---------------------------------------------------------------- where each tool keeps its chats
def claude_files():
    return glob.glob(os.path.join(CLAUDE_DIR, 'projects', '*', '*.jsonl'))


def codex_files():
    return (glob.glob(os.path.join(CODEX_DIR, 'sessions', '**', '*.jsonl'), recursive=True)
            + glob.glob(os.path.join(CODEX_DIR, 'archived_sessions', '*.jsonl*')))


def antigravity_files():
    return [f for d in ANTIGRAVITY_DIRS for f in glob.glob(os.path.join(d, 'brain', '*', '.system_generated', 'logs', 'transcript.jsonl'))]


def gemini_chats():
    return [f for ext in ('json', 'jsonl') for f in glob.glob(os.path.join(GEMINI_DIR, 'tmp', '*', 'chats', '*.' + ext))]


def gemini_logs():
    return glob.glob(os.path.join(GEMINI_DIR, 'tmp', '*', 'logs.json'))


def read_history(agent):
    """What you typed in the terminal, from a tool's own prompt history: (session, time, text, folder).
    Claude Code and Codex keep this file after a chat's full log is gone."""
    folder, sid, when, said = {
        'Claude Code': (CLAUDE_DIR, 'sessionId', 'timestamp', 'display'),
        'Codex': (CODEX_DIR, 'session_id', 'ts', 'text'),
    }[agent]
    try:
        with open(os.path.join(folder, 'history.jsonl'), encoding='utf-8', errors='replace') as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                t = local(d.get(when)) if isinstance(d, dict) else None
                text = d.get(said) if t else None
                if isinstance(text, str) and text.strip():
                    yield d.get(sid) or '', t, PASTE_MARK_RE.sub(PASTED, text).strip(), d.get('project') or ''
    except OSError:
        return


# ---------------------------------------------------------------- one month's bucket
def new_bucket():
    return {
        'prompts': 0, 'sessions': set(), 'days': collections.Counter(), 'hours': [0] * 24, 'weekdays': [0] * 7,
        'agents': collections.Counter(), 'skills': collections.Counter(), 'projects': collections.Counter(),
        'models': collections.defaultdict(set),
        'phrases': collections.Counter(), 'session_prompts': collections.Counter(), 'session_info': {}, 'agent_first': {},
    }


class Counter:
    """Counts typed messages that contain a phrase, so nobody has to count by eye."""
    def __init__(self, spec):
        self.spec = spec
        words = [re.escape(w.strip()) for w in spec.split('|') if w.strip()]
        if not words:
            sys.exit('--count needs a word or phrase')
        words = [w.replace(r'\ ', r'\s+') for w in words]
        self.any = re.compile(r'(?<!\w)(?:%s)(?!\w)' % '|'.join(words), re.I)
        self.whole = re.compile(r'\s*(?:%s)[\s.!?]*' % '|'.join(words), re.I)
        self.typed = self.exact = self.long = 0
        self.examples = []

    def add(self, t, agent, text):
        text = PASTE_RE.sub(' ', text or '')
        if not self.any.search(text):
            return
        if len(text.split()) > LONG:
            self.long += 1
            return
        self.typed += 1
        self.exact += bool(self.whole.fullmatch(text))
        self.examples.append((t, agent, ' '.join(text.split())[:160]))

    def result(self):
        ex = sorted(self.examples, key=lambda x: x[0])
        pick = [ex[i * (len(ex) - 1) // 4] for i in range(5)] if len(ex) > 5 else ex  # spread over the period
        return {
            'phrase': self.spec, 'messages': self.typed, 'whole_message': self.exact, 'left_out_long_messages': self.long,
            'examples': [{'date': t.strftime('%Y-%m-%d'), 'agent': a, 'text': s} for t, a, s in pick],
        }


class Reader:
    def __init__(self, start, end, skip=()):
        self.start, self.end, self.skip = start, end, set(skip)
        self.b = collections.defaultdict(new_bucket)
        self.seen = set()
        self.first = None
        self.copies, self.texts = [], set()
        self.earlier = set()  # tools with logs from before the period
        self.notes = []
        self.counters = []
        self.typed = None  # a list when --messages is used
        self.typed_only = set()  # months with messages from a prompt history
        self.cwds = set()  # folders you worked in, for the git count
        self.said = collections.defaultdict(list)  # when each message was typed, to spot copies

    def inside(self, t):
        return t is not None and self.start <= t < self.end

    def prompt(self, agent, sid, t, text, cwd, project_override=None, copied=False):
        if copied:  # decide at the end: count it only if the chat it came from isn't here
            self.copies.append((agent, sid, t, text, cwd))
            return
        if t is not None and t < self.start:
            self.earlier.add(agent)
        if not self.inside(t) or (cwd or '').startswith(TEMP_DIRS):
            return
        project = project_override or proj(cwd)
        if (text or '').startswith(AUTOMATED):
            return
        # one message per moment in a session, and once only when a forked session repeats the original's messages
        keys = {(agent, sid, t.isoformat()), (agent, t.isoformat(), text)}
        if keys & self.seen:
            return
        self.seen |= keys
        if agent == 'Codex':
            self.texts.add(text)
        self.said[(agent, ' '.join((text or '').split()))].append(t)
        if cwd and project not in self.skip:
            self.cwds.add(cwd)
        b = self.b[(t.strftime('%Y-%m'), project)]
        day = t.strftime('%Y-%m-%d')
        b['prompts'] += 1
        b['sessions'].add(agent + ':' + sid)
        b['days'][day] += 1
        b['hours'][t.hour] += 1
        b['weekdays'][t.weekday()] += 1
        b['agents'][agent] += 1
        b['agent_first'][agent] = min(day, b['agent_first'].get(agent, day))
        if self.counters and project not in self.skip:
            for c in self.counters:
                c.add(t, agent, text)
        if self.typed is not None and text and project not in self.skip:
            self.typed.append((t, agent, project, ' '.join(PASTE_RE.sub(PASTED, text).split()), sid))
        p = phrase(text) if text and not text.startswith('[') else None
        if p:
            b['phrases'][p] += 1
        s = agent + ':' + sid
        b['session_prompts'][s] += 1
        info = b['session_info'].setdefault(s, {'project': project, 'agent': agent, 'start': t, 'end': t})
        info['start'], info['end'] = min(info['start'], t), max(info['end'], t)
        if text and not text.startswith('[') and project not in self.skip and (self.first is None or t < self.first[0]):
            self.first = (t, text.strip()[:160], agent)

    def once(self, key):
        """False if this key was already counted. No key means always count."""
        if key is None:
            return True
        if key in self.seen:
            return False
        self.seen.add(key)
        return True

    def skill(self, t, name, cwd, project_override=None, key=None):
        if not self.once(key):
            return
        if self.inside(t) and name and not (cwd or '').startswith(TEMP_DIRS):
            self.b[(t.strftime('%Y-%m'), project_override or proj(cwd))]['skills'][name.strip().lstrip('/')] += 1

    def model(self, t, name, cwd, sid, project_override=None, key=None):
        if not self.once(key):
            return
        if self.inside(t) and name and not name.startswith('<') and not (cwd or '').startswith(TEMP_DIRS):
            self.b[(t.strftime('%Y-%m'), project_override or proj(cwd))]['models'][name].add(sid)

    def read_all(self, how, files):
        """Read log files in a few processes, then count what they found here, in the usual order."""
        done = {}
        if sum(os.path.getsize(f) for f in files if os.path.exists(f)) > SMALL:
            try:
                with concurrent.futures.ProcessPoolExecutor(min(WORKERS, os.cpu_count() or 1)) as pool:
                    jobs = {pool.submit(record, how, f, self.start, self.end, TZ): f for f in sorted(files, key=os.path.getsize, reverse=True)}
                    for j in concurrent.futures.as_completed(jobs):
                        done[jobs[j]] = j.result()
            except Exception:  # some sandboxes don't allow extra processes: read the rest here
                pass
        read = 0
        for f in files:
            events, notes, ok = done.pop(f, None) or record(how, f, self.start, self.end, TZ)
            read += ok
            self.notes += [n for n in notes if n not in self.notes]
            for name, args, kw in events:
                getattr(self, name)(*args, **kw)
        return read

    def history(self, agent, have):
        """Add what you typed in chats whose full log is gone. `have` holds the sessions still on disk."""
        logged = min((t for (a, _), ts in self.said.items() if a == agent for t in ts), default=None)
        added = 0
        for sid, t, text, cwd in read_history(agent):
            if sid in have or (not sid and logged and t >= logged):  # old entries have no session to match
                continue
            m = SLASH_RE.match(text)
            name = m.group(1) if m else None
            if text.startswith('!') or text.lower() in ('exit', 'quit') or (name and name.split(':')[-1] in BUILTIN_CMDS):
                continue
            if any(abs((t - x).total_seconds()) < 60 for x in self.said.get((agent, ' '.join(text.split())), ())):
                continue  # a forked chat that is still here holds a copy
            before = len(self.seen)
            self.prompt(agent, sid or 'history ' + t.strftime('%Y-%m-%d'), t, text, cwd)
            if len(self.seen) > before:
                added += 1
                self.typed_only.add(t.strftime('%Y-%m'))
                if name and agent == 'Claude Code':
                    self.skill(t, name, cwd)
        if added:
            self.notes.append('%s: %d messages come from its prompt history because the full chats are gone. '
                              'It covers the terminal only, with no models or replies.' % (agent, added))
        return added

    # ------------------------------------------------------------ Claude Code
    def _cc_file(self, f):
        with open(f, 'rb') as fh:
            for raw in fh:
                user = b'"type":"user"' in raw
                if not user and b'"type":"assistant"' not in raw:
                    continue
                line = raw.decode('utf-8', 'replace')
                if user and ('"type":"user"' in line[:4000] or len(line) < 200000):
                    self._cc_user(line)
                elif '"type":"assistant"' in line:
                    self._cc_asst(line)
        return True

    def claude(self):
        files = claude_files()
        stats, todo = {'files': len(files), 'read': 0}, []
        for f in files:
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    self.earlier.add('Claude Code')
                    continue
                todo.append(f)
            except OSError:
                continue
        stats['read'] = self.read_all('_cc_file', todo)
        stats['from_history'] = self.history('Claude Code', {os.path.basename(f)[:-6] for f in files})
        return stats

    def _cc_user(self, line):
        try:
            d = json.loads(line)
        except ValueError:
            return
        if d.get('type') != 'user' or d.get('isSidechain') or d.get('isMeta') or d.get('isCompactSummary') \
                or d.get('isVisibleInTranscriptOnly'):
            return
        origin = (d.get('origin') or {}).get('kind')
        if origin and origin != 'human':
            return
        c = (d.get('message') or {}).get('content')
        if isinstance(c, list):
            if any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
                return
            c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text') or \
                ('[image]' if any(isinstance(x, dict) and x.get('type') == 'image' for x in c) else '')
        if not isinstance(c, str) or not c.strip():
            return
        t = local(d.get('timestamp', ''))
        text = APP_NOTE_RE.sub(' ', c).strip()
        if text.startswith('<pasted_content'):
            text = PASTE_RE.sub(PASTED, text).strip()
        if not text:
            return
        m = re.search(r'<command-name>/?([\w:.-]+)</command-name>', text)
        if m:
            name = m.group(1)
            if name.split(':')[-1] in BUILTIN_CMDS:
                return
            self.skill(t, name, d.get('cwd'))
            args = re.search(r'<command-args>(.*?)</command-args>', text, re.S)
            text = '/' + name + (' ' + args.group(1).strip() if args and args.group(1).strip() else '')
        elif text.startswith('<') or text.startswith('Caveat:') or text.startswith('[Request interrupted'):
            return
        cwd = d.get('cwd') or ''
        self.prompt('Claude Code', d.get('sessionId', ''), t, text, cwd)

    def _cc_asst(self, line):
        try:
            d = json.loads(line)
        except ValueError:
            return
        if d.get('isSidechain'):
            return
        t = local(d.get('timestamp', ''))
        msg = d.get('message') or {}
        mid = msg.get('id')
        if mid:
            self.model(t, msg.get('model'), d.get('cwd'), 'cc:' + str(d.get('sessionId')), key=('m', mid))
        for x in msg.get('content') or []:
            if isinstance(x, dict) and x.get('type') == 'tool_use' and x.get('name') == 'Skill':
                self.skill(t, (x.get('input') or {}).get('skill'), d.get('cwd'), key=('s', x.get('id')))

    # ------------------------------------------------------------ Codex
    def codex(self):
        files = codex_files()
        stats, todo = {'files': len(files), 'read': 0}, []
        for f in files:
            m = re.search(r'rollout-(\d{4})-(\d{2})-(\d{2})', f)
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    self.earlier.add('Codex')
                    continue
                if m and dt.datetime(*map(int, m.groups())).astimezone() >= self.end + dt.timedelta(days=1):  # names use the time zone of that day
                    continue
                todo.append(f)
            except OSError:
                continue
        stats['read'] = self.read_all('_cx_file', todo)
        packed = 'zstd' in ' '.join(self.notes)  # archived chats that couldn't be opened
        have = {m.group(1) for f in files if not (packed and f.endswith('.zst')) for m in [re.search(r'([0-9a-f-]{36})\.jsonl', f)] if m}
        stats['from_history'] = self.history('Codex', have)
        for c in sorted(self.copies, key=lambda c: c[2]):
            if c[3] not in self.texts:
                self.prompt(*c)
        return stats

    def _cx_file(self, f):
        lines = self._open(f)
        if lines is None:
            return False
        self._codex_file(lines)
        return True

    def _open(self, f):
        if not f.endswith('.zst'):
            return open(f, 'rb')
        try:
            from compression import zstd  # Python 3.14+
            return zstd.open(f, 'rb')
        except ImportError:
            pass
        try:
            out = subprocess.run(['zstd', '-dc', f], capture_output=True, timeout=60).stdout
            return out.split(b'\n')
        except (OSError, subprocess.SubprocessError):
            if 'zstd' not in ' '.join(self.notes):
                self.notes.append('Skipped archived Codex sessions: install zstd (brew install zstd) to read them.')
            return None

    def _codex_file(self, lines):
        sid, cwd, model, copied = None, None, None, None
        with_close = hasattr(lines, 'close')
        try:
            for raw in lines:
                head = raw[:200]
                if b'"session_meta"' not in head and b'"turn_context"' not in head and not (b'"response_item"' in head and b'"role":"user"' in raw):
                    continue
                line = raw.decode('utf-8', 'replace')
                if '"session_meta"' in line[:200]:
                    try:
                        d = json.loads(line)
                        p = d['payload']
                    except (ValueError, KeyError):
                        return
                    if p.get('parent_thread_id') or isinstance(p.get('source'), dict) or p.get('source') == 'exec':
                        return  # a subagent, a reviewer, or a script running codex exec: not you
                    sid, cwd = p.get('id'), p.get('cwd')
                    began = local(d.get('timestamp', '')) if p.get('forked_from_id') else None
                    copied = began and began + dt.timedelta(seconds=3)  # a fork starts by copying the old chat in at once
                elif '"turn_context"' in line[:200]:
                    try:
                        d = json.loads(line)
                        p = d['payload']
                        model, cwd = p.get('model') or model, p.get('cwd') or cwd
                        self.model(local(d.get('timestamp', '')), model, cwd, 'cx:' + str(sid))
                    except (ValueError, KeyError):
                        pass
                elif '"role":"user"' in line and '"response_item"' in line[:200] and len(line) < 400000:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    p = d.get('payload') or {}
                    text = ' '.join(x.get('text', '') for x in p.get('content') or [] if isinstance(x, dict)).strip()
                    t = local(d.get('timestamp', ''))
                    old = bool(copied and t and t <= copied)
                    if text.startswith('<skill>'):
                        if old:
                            continue
                        m = re.search(r'<name>([^<]+)</name>', text)
                        self.skill(t, m and m.group(1), cwd)
                        continue
                    if text.startswith(CODEX_PREAMBLE):
                        m = re.search(r'^## My request(?: for Codex)?:\s*(.*)', text, re.S | re.M)
                        text = m.group(1).strip() if m else '[files]'
                    if not text or text.startswith('<') or text.startswith('# AGENTS.md'):
                        continue
                    self.prompt('Codex', sid or 'unknown', t, text, cwd, copied=old)
        finally:
            if with_close:
                lines.close()

    # ------------------------------------------------------------ Antigravity
    def antigravity(self):
        files = antigravity_files()
        stats = {'files': len(files), 'read': 0}
        for f in files:
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    self.earlier.add('Antigravity')
                    continue
                stats['read'] += 1
                # brain/<conv_id>/.system_generated/logs/transcript.jsonl
                sid = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(f))))
                self._ag_file(f, sid)
            except OSError:
                continue
        return stats

    def _ag_file(self, path, sid):
        events = []
        project = None
        with open(path, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                if len(line) > 500000:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                events.append(d)
                if project is None and d.get('tool_calls'):
                    for tc in d.get('tool_calls') or []:
                        args = tc.get('args') if isinstance(tc, dict) else None
                        if not isinstance(args, dict):
                            continue
                        for k in ('Cwd', 'Path', 'Directory', 'CommandLine'):
                            val = args.get(k)
                            if isinstance(val, str):
                                if '/skills/' in val or '/.gemini/' in val:
                                    continue  # reading a skill or its own files, not working in a project
                                cand = infer_project_from_command(val) if k == 'CommandLine' else infer_project_from_path(val)
                                if cand and cand not in ('skills', 'antigravity', 'antigravity-ide', 'antigravity-cli', '.gemini', 'brain'):
                                    project = cand
                                    break
                        if project:
                            break
        proj_name = project or 'antigravity'
        seen_skills = set()
        for d in events:
            t = local(d.get('created_at'))
            etype = d.get('type')
            if etype == 'USER_INPUT' and d.get('source') == 'USER_EXPLICIT':
                raw = d.get('content') or ''
                m = USER_REQ_RE.search(raw)
                text = (m.group(1) if m else raw).strip()
                if not text or text.startswith('<'):
                    continue
                sm = SLASH_RE.match(text)
                if sm:
                    sname = sm.group(1).split(':')[-1]
                    if sname not in BUILTIN_CMDS:
                        self.skill(t, sname, '', project_override=proj_name)
                        seen_skills.add((d.get('step_index'), sname))
                self.prompt('Antigravity', sid, t, text, '', project_override=proj_name)
            elif etype == 'PLANNER_RESPONSE':
                if d.get('model'):
                    self.model(t, d.get('model'), '', 'ag:' + sid, project_override=proj_name)
                for tc in d.get('tool_calls') or []:
                    if not isinstance(tc, dict) or tc.get('name') != 'read_file':
                        continue
                    p = (tc.get('args') or {}).get('Path') or ''
                    sm = SKILL_PATH_RE.search(p)
                    if sm:
                        sname = sm.group(1)
                        k = (sid, sname)
                        if k not in seen_skills:
                            seen_skills.add(k)
                            self.skill(t, sname, '', project_override=proj_name)

    # ------------------------------------------------------------ Gemini CLI
    def gemini_cli(self):
        chat_files, log_files = gemini_chats(), gemini_logs()
        stats, have = {'files': len(chat_files) + len(log_files), 'read': 0}, set()
        for f in chat_files:
            try:
                sid, msgs = self._gc_chat(f)
                have.add(sid)
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    self.earlier.add('Gemini CLI')
                    continue
                stats['read'] += 1
                for msg in msgs:
                    role = (msg.get('type') or msg.get('role') or '').lower()
                    t = local(msg.get('timestamp') or msg.get('createdAt'))
                    if role == 'user':
                        c = msg.get('content') or msg.get('text') or ''
                        if isinstance(c, dict):
                            c = [c]
                        if isinstance(c, list):
                            c = ' '.join(x if isinstance(x, str) else x.get('text') or '' for x in c if isinstance(x, (str, dict)))
                        self._gc_prompt(sid, t, str(c).strip())
                    elif msg.get('model'):
                        self.model(t, msg.get('model'), '', 'gc:' + sid, project_override='gemini-cli')
            except (OSError, ValueError):
                continue
        for f in log_files:  # what you typed, kept after the chats themselves are deleted
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    self.earlier.add('Gemini CLI')
                    continue
                stats['read'] += 1
                with open(f, encoding='utf-8', errors='replace') as fh:
                    entries = json.load(fh)
                for e in entries if isinstance(entries, list) else ():
                    if isinstance(e, dict) and e.get('type') == 'user':
                        sid = str(e.get('sessionId') or os.path.basename(os.path.dirname(f)))
                        t = local(e.get('timestamp'))
                        if sid not in have and t:
                            self._gc_prompt(sid, t, str(e.get('message') or '').strip())
                            self.typed_only.add(t.strftime('%Y-%m'))
            except (OSError, ValueError):
                continue
        return stats

    def _gc_chat(self, f):
        """A chat's session ID and messages. Older versions save one JSON document, newer ones a line per event."""
        with open(f, encoding='utf-8', errors='replace') as fh:
            if f.endswith('.json'):
                data = json.load(fh)
                parts = [data if isinstance(data, dict) else {'messages': data}]
            else:
                parts = []
                for line in fh:
                    try:
                        parts.append(json.loads(line))
                    except ValueError:
                        continue
        sid, msgs = None, {}
        for p in parts:
            if not isinstance(p, dict):
                continue
            sid = sid or p.get('sessionId')
            p = p['$set'] if isinstance(p.get('$set'), dict) else p
            for m in p['messages'] if isinstance(p.get('messages'), list) else [p] if p.get('timestamp') else []:
                if isinstance(m, dict):
                    msgs.setdefault(m.get('id') or len(msgs), m)
        return str(sid or os.path.splitext(os.path.basename(f))[0]), list(msgs.values())

    def _gc_prompt(self, sid, t, text):
        m = SLASH_RE.match(text)
        if text and not text.startswith('<') and not (m and m.group(1).split(':')[-1] in BUILTIN_CMDS):
            self.prompt('Gemini CLI', sid, t, text, '', project_override='gemini-cli')


class Recorder(Reader):
    """Reads one log and lists what it found, so logs can be read side by side and counted in order."""
    def __init__(self, start, end):
        super().__init__(start, end)
        self.events = []

    def prompt(self, *args, **kw):
        self.events.append(('prompt', args, kw))

    def skill(self, *args, key=None, **kw):
        if self.once(key):
            self.events.append(('skill', args, dict(kw, key=key)))

    def model(self, *args, key=None, **kw):
        if self.once(key):
            self.events.append(('model', args, dict(kw, key=key)))


def record(how, f, start, end, tz):
    global TZ
    TZ = tz
    r = Recorder(start, end)
    try:
        ok = getattr(r, how)(f)
    except OSError:
        ok = False
    return r.events, r.notes, bool(ok)


# ---------------------------------------------------------------- themes
def write_chats(path, typed):
    """The biggest chats plus an even sample of the rest, one per line, for the AI to label by topic."""
    chats = collections.defaultdict(list)
    for t, agent, project, text, sid in sorted(typed):
        chats[(agent, sid)].append((t, project, text))
    order = sorted(chats.values(), key=lambda c: (-len(c), c[0][0]))
    total, big, n = len(typed), [], 0
    while order and len(big) < CHATS_TOP and n < total * CHATS_SHARE:
        big.append(order.pop(0))
        n += len(big[-1])
    if len(order) <= CHATS_SAMPLE:
        small = order
    else:
        small = [order[int((i + .5) * len(order) / CHATS_SAMPLE)] for i in range(CHATS_SAMPLE)]
    each = (total - n) / (sum(len(c) for c in small) or 1)
    def said(text):  # links and file paths say little about the topic
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text.replace(PASTED.strip(), ' '))
        return ' '.join(re.sub(r'https?://\S+|<[^>]*>|(?:[\w.~-]*/){2,}\S*', ' ', text).split())
    path = os.path.abspath(os.path.expanduser(path))
    with open(path, 'w', encoding='utf-8') as fh:
        os.chmod(path, 0o600)
        for i, c in enumerate(big + small, 1):
            every = [said(x[2]) or x[2] for x in c]
            says = [s for s in every if len(s.split()) >= 5] or every
            says = [says[j * (len(says) - 1) // 3] for j in range(4)] if len(says) > 4 else says
            fh.write('%d\t%.1f\t%s\t%s\t%s\n' % (
                i, len(c) * (1 if i <= len(big) else each), c[0][0].strftime('%Y-%m-%d'), c[0][1], ' | '.join(s[:120] for s in says)))
    return path, len(big) + len(small), len(chats)


def theme_shares(chats, labels):
    """Percent of messages per theme, from --chats and a file with one 'number<TAB>theme' line per chat."""
    with open(os.path.expanduser(chats), encoding='utf-8') as fh:
        weight = {x[0]: float(x[1]) for x in (l.split('\t') for l in fh) if len(x) > 1}
    themes, used = collections.Counter(), set()
    with open(os.path.expanduser(labels), encoding='utf-8') as fh:
        for line in fh:
            n, _, theme = line.strip().partition('\t')
            if n in weight and n not in used and theme.strip():
                used.add(n)
                themes[theme.strip()] += weight[n]
    total = sum(themes.values()) or 1
    exact = {k: v / total * 100 for k, v in themes.items()}
    share = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: share[k] - exact[k])[:100 - sum(share.values()) if exact else 0]:
        share[k] += 1  # so the shares add up to 100
    missing = sorted(set(weight) - used, key=int)
    return {'themes': [{'title': k, 'share': share[k]} for k, _ in themes.most_common()], 'chats_without_a_label': missing}


# ---------------------------------------------------------------- saving and merging months
def proj(cwd):
    if NO_PROJECT_RE.search(cwd or ''):
        return NO_PROJECT
    return os.path.basename((cwd or '').rstrip('/')) or '(none)'


def freeze_month(buckets):
    """One month as plain JSON, split by project folder so a run can leave folders out."""
    ps = {p: freeze(b) for p, b in buckets.items()}
    return {'v': 2, 'prompts': sum(x['prompts'] for x in ps.values()), 'projects': ps}


def freeze(b):
    """A bucket as plain JSON, keeping only what is safe to keep."""
    sess = sorted(b['session_prompts'].items(), key=lambda kv: -kv[1])
    longest = None
    if sess:
        s, n = sess[0]
        i = b['session_info'][s]
        longest = {
            'prompts': n, 'agent': i['agent'], 'project': i['project'], 'date': i['start'].strftime('%Y-%m-%d'),
            'days_open': (i['end'].date() - i['start'].date()).days + 1,
        }
    return {
        'prompts': b['prompts'], 'sessions': sorted(b['sessions']), 'days': dict(b['days']), 'hours': b['hours'],
        'weekdays': b['weekdays'], 'agents': dict(b['agents']), 'skills': dict(b['skills']),
        'models': {k: sorted(v) for k, v in b['models'].items()},
        'phrases': {k: v for k, v in b['phrases'].items() if v >= 3},
        'longest_session': longest, 'agent_first': b['agent_first'],
    }


def load_snap(month):
    try:
        with open(os.path.join(SNAP_DIR, month + '.json')) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def saw_more(month, snap, live, tz_name):
    """True if a saved month counted more than the logs still on disk do."""
    if not snap or (live and snap.get('v') != live['v']):
        return False
    moved = 0
    if snap.get('timezone') and snap['timezone'] != tz_name:
        # Another time zone can move the first or last day's messages into the next month over.
        y, m = map(int, month.split('-'))
        last = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
        moved = max(sum(x['days'].get(d, 0) for x in snap['projects'].values()) for d in (month + '-01', last.isoformat()))
    return snap.get('prompts', 0) - moved > (live['prompts'] if live else 0)


def keep_details(snap, live):
    """A prompt history has no models or skills the AI picked itself, so keep the ones an earlier run saved."""
    if not snap or snap.get('v') != live['v']:
        return
    for name, old in snap['projects'].items():
        new = live['projects'].get(name)
        if new:
            for k, v in (old.get('models') or {}).items():
                new['models'][k] = sorted(set(v) | set(new['models'].get(k, [])))
            for k, v in (old.get('skills') or {}).items():
                new['skills'][k] = max(v, new['skills'].get(k, 0))


def save_snap(month, fb):
    old = load_snap(month)
    if saw_more(month, old, fb, fb.get('timezone')):
        return 'kept'  # an earlier read saw more of this month than is left on disk
    os.makedirs(SNAP_DIR, exist_ok=True)
    fb = dict(fb, saved=dt.datetime.now().astimezone().isoformat(timespec='seconds'))
    with open(os.path.join(SNAP_DIR, month + '.json'), 'w') as fh:
        json.dump(fb, fh)
    return 'saved'


def forget_phrases(month, skip):
    """Saved months keep only counts for skipped folders, never words typed in them."""
    snap = load_snap(month)
    mine = [b for p, b in ((snap or {}).get('projects') or {}).items() if p in skip and b.get('phrases')]
    if mine:
        for b in mine:
            b['phrases'] = {}
        with open(os.path.join(SNAP_DIR, month + '.json'), 'w') as fh:
            json.dump(snap, fh)


def write_messages(path, typed):
    """One line per message, oldest first. Very long ones are cut: they are mostly pasted text."""
    path = os.path.abspath(os.path.expanduser(path))
    with open(path, 'w', encoding='utf-8') as fh:
        os.chmod(path, 0o600)
        for t, agent, project, text, _ in sorted(typed):
            fh.write('%s\t%s\t%s\t%s\n' % (t.strftime('%Y-%m-%d %H:%M'), agent, project, text[:CUT] + (' [cut]' if len(text) > CUT else '')))
    return path


def count_from(path, counters):
    """Count phrases in a file --messages wrote, without reading the logs again."""
    with open(os.path.expanduser(path), encoding='utf-8') as fh:
        for line in fh:
            when, agent, _, text = line.rstrip('\n').split('\t', 3)
            for c in counters:
                c.add(dt.datetime.strptime(when, '%Y-%m-%d %H:%M'), agent, text.replace(PASTED.strip(), ' '))


def months_between(start, end):
    y, m = start.year, start.month
    while month_start(y, m) < end:
        yield '%04d-%02d' % (y, m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def combine(months, skip=()):
    tot = {
        'prompts': 0, 'sessions': 0, 'days': collections.Counter(), 'hours': [0] * 24, 'weekdays': [0] * 7,
        'agents': collections.Counter(), 'skills': collections.Counter(), 'projects': collections.Counter(),
        'project_days': collections.Counter(), 'project_dates': collections.defaultdict(set),
        'models': collections.defaultdict(set), 'phrases': collections.Counter(), 'longest': None, 'old_format': [], 'session_ids': set(),
    }
    for mo, month in months.items():
        if month.get('v') != 2:
            tot['old_format'].append(mo)
            month = {'projects': {'(all)': month}}
        for name, fb in month['projects'].items():
            if name in skip:
                continue
            add_bucket(tot, name, fb)
    return tot


def add_bucket(tot, name, fb):
    tot['prompts'] += fb['prompts']
    if isinstance(fb['sessions'], list):  # a session that moved between folders counts once
        new = set(fb['sessions']) - tot['session_ids']
        tot['session_ids'] |= new
        tot['sessions'] += len(new)
    else:
        tot['sessions'] += fb['sessions']
    tot['days'].update(fb['days'])
    for i in range(24):
        tot['hours'][i] += fb['hours'][i]
    for i in range(7):
        tot['weekdays'][i] += fb['weekdays'][i]
    for k in ('agents', 'skills', 'phrases'):
        tot[k].update(fb[k])
    for k, v in (fb.get('models') or {}).items():
        tot['models'][k].update(v if isinstance(v, list) else [])
    if 'projects' in fb:  # old single-bucket format
        for k, v in fb['projects'].items():
            tot['projects'][k] += v['prompts']
            tot['project_days'][k] += v['days']
    else:
        tot['projects'][name] += fb['prompts']
        tot['project_days'][name] += len(fb['days'])
        tot['project_dates'][name].update(fb['days'])
    ls = fb.get('longest_session')
    if ls and (not tot['longest'] or ls['prompts'] > tot['longest']['prompts']):
        tot['longest'] = ls


def logs_start(months, start, earlier, skip=()):
    """Tools whose logs begin over a week into the period, with the first day each one was seen."""
    first = {}
    for month in months.values():
        for name, b in month['projects'].items() if month.get('v') == 2 else ():
            for agent, day in (b.get('agent_first') or {}).items() if name not in skip else ():
                first[agent] = min(day, first.get(agent, day))
    before = set(earlier)
    for f in glob.glob(os.path.join(SNAP_DIR, '????-??.json')):
        mo = os.path.basename(f)[:7]
        if mo < start.strftime('%Y-%m'):
            for b in ((load_snap(mo) or {}).get('projects') or {}).values():
                before.update(b.get('agents') or {})
    late = (start.date() + dt.timedelta(days=7)).isoformat()
    return {a: d for a, d in sorted(first.items(), key=lambda kv: kv[1]) if d > late and a not in before}


def streak(days):
    ds = sorted(dt.date.fromisoformat(d) for d in days)
    best = run = 0
    for i, d in enumerate(ds):
        run = run + 1 if i and (d - ds[i - 1]).days == 1 else 1
        best = max(best, run)
    return best


def first_time(path):
    """When a log starts: its first timestamp, or the file's own date if it has none near the top."""
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            for _, line in zip(range(20), fh):
                m = re.search(r'"(?:timestamp|created_at)":\s*"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)', line)
                if m:
                    return dt.datetime.fromisoformat(m.group(1) + '+00:00').timestamp()
    except OSError:
        pass
    return os.path.getmtime(path)


# ---------------------------------------------------------------- git
def git_commits(projects_cwds, start, end, skip=()):
    """Your commits in the repos your AI tools worked in. Worktrees and copies of a repo count once."""
    def git(where, *args, env=None):
        r = subprocess.run(['git', '-C', where] + list(args), capture_output=True, text=True, env=env)
        return r.stdout.strip() if r.returncode == 0 else ''
    repos = {}
    for cwd in sorted(projects_cwds):
        if not os.path.isdir(cwd):
            continue
        top, common = git(cwd, 'rev-parse', '--show-toplevel'), git(cwd, 'rev-parse', '--git-common-dir')
        if not top or not common:
            continue
        common = os.path.realpath(os.path.join(cwd, common))
        name = os.path.basename(os.path.dirname(common) if os.path.basename(common) == '.git' else top)
        if name not in skip:
            repos[common] = (name, top)
    seen, dates = set(), collections.defaultdict(list)
    for name, top in sorted(repos.values()):
        me = git(top, 'config', 'user.email')
        if not me:
            continue
        for line in git(
            top, 'log', '--all', '--no-merges', '--author=' + me, '--since=' + start.isoformat(),
            '--until=' + end.isoformat(), '--format=%H %ad', '--date=format-local:%Y-%m-%d',
            env=dict(os.environ, TZ=str(TZ)) if TZ else None,
        ).splitlines():
            sha, day = line.split()
            if sha not in seen:
                seen.add(sha)
                dates[name].append(day)
    every = [d for ds in dates.values() for d in ds]
    weeks = collections.Counter((dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat() for d in every)
    return {
        'commits': len(every), 'repos': len(dates),
        'by_month': dict(sorted(collections.Counter(d[:7] for d in every).items())),
        'by_week_starting': dict(sorted(weeks.items())) if (end - start).days < 32 else None,
        'top_repos': [
            {'name': n, 'commits': len(ds), 'first': min(ds), 'last': max(ds)}
            for n, ds in sorted(dates.items(), key=lambda kv: -len(kv[1]))[:10]
        ],
    }


def cwds_seen(start, skip=()):
    """Working folders from recent sessions, for the git count."""
    out = set()
    skip_set = set(skip)
    for f in claude_files():
        try:
            if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < start:
                continue
            with open(f, encoding='utf-8', errors='replace') as fh:
                for line in fh:
                    m = re.search(r'"cwd":"([^"]+)"', line[:3000])
                    if m:
                        if proj(m.group(1)) not in skip_set:
                            out.add(m.group(1))
                        break
        except OSError:
            continue
    for f in codex_files():
        if f.endswith('.zst'):
            continue  # Reader already has these folders
        try:
            if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < start:
                continue
            with open(f, encoding='utf-8', errors='replace') as fh:
                m = re.search(r'"cwd":"([^"]+)"', fh.readline())
                if m and proj(m.group(1)) not in skip_set:
                    out.add(m.group(1))
        except OSError:
            continue
    for f in antigravity_files():
        try:
            if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < start:
                continue
            with open(f, encoding='utf-8', errors='replace') as fh:
                for i, line in enumerate(fh):
                    if i > 40:
                        break
                    for m in re.finditer(r'"(?:Path|Cwd|Directory)"\s*:\s*"([^"]+)"', line):
                        root = infer_repo_root_from_path(m.group(1))
                        if root and proj(root) not in skip_set:
                            out.add(root)
        except OSError:
            continue
    return out


# ---------------------------------------------------------------- periods & detection
def parse_period(s, now):
    if s in (None, 'month', 'mtd'):
        s = now.strftime('%Y-%m')
    if s in ('year', 'ytd'):
        s = str(now.year)
    if re.fullmatch(r'\d{4}', s):
        y = int(s)
        start = month_start(y, 1)
        end = min(month_start(y + 1, 1), now)
        return 'year', start, end, str(y)
    if re.fullmatch(r'\d{4}-\d{2}', s):
        y, m = map(int, s.split('-'))
        start = month_start(y, m)
        nxt = month_start(y + (m == 12), m % 12 + 1)
        end = min(nxt, now)
        return 'month', start, end, start.strftime('%B %Y')
    sys.exit('period must be YYYY, YYYY-MM, month or year')


def list_md_files(paths, limit=15):
    found, seen = [], set()
    for pat in paths:
        for p in sorted(glob.glob(pat, recursive=True)):
            rp = os.path.realpath(p)
            if rp not in seen and os.path.isfile(p) and os.path.getsize(p) > 0:
                seen.add(rp)
                found.append(short_path(p))
    return found[:limit], len(found)


def detect():
    out = {
        'claude_code': None,
        'codex': None,
        'antigravity': None,
        'gemini_cli': None,
        'saved_months': [],
        'saved_plans': [],
        'config': os.path.exists(os.path.join(STATE, 'config.md')),
        'computer_timezone': computer_timezone(),
        'saved_timezone': saved_timezone(),
    }

    # Claude Code
    cc = claude_files()
    cc_typed = min((t for _, t, _, _ in read_history('Claude Code')), default=None)
    cc_mems, cc_mem_total = list_md_files([os.path.join(CLAUDE_DIR, 'projects', '*', 'memory', '*.md')])
    cc_inst = os.path.join(CLAUDE_DIR, 'CLAUDE.md')
    if cc or cc_typed or cc_mems or os.path.exists(cc_inst):
        info = {'installed': True, 'sessions': len(cc), 'memory_files_count': cc_mem_total, 'memory_files': cc_mems}
        if os.path.exists(cc_inst):
            info['instruction_file'] = short_path(cc_inst)
        if cc_typed:
            info['typed_messages_since'] = cc_typed.date().isoformat()
        if cc:
            times = sorted(first_time(f) for f in cc)
            keep = None
            try:
                with open(os.path.join(CLAUDE_DIR, 'settings.json')) as fh:
                    keep = json.load(fh).get('cleanupPeriodDays')
            except (OSError, ValueError):
                pass
            info.update({
                'oldest': dt.date.fromtimestamp(times[0]).isoformat(),
                'newest': dt.date.fromtimestamp(max(os.path.getmtime(f) for f in cc)).isoformat(),
                'cleanupPeriodDays': keep if keep is not None else '30 (default)',
                'keeps_a_year': bool(keep and keep >= 366),
                'days_of_logs': (dt.date.today() - dt.date.fromtimestamp(times[0])).days,
            })
        out['claude_code'] = info

    # Codex / ChatGPT
    cx = codex_files()
    cx_mems, cx_mem_total = list_md_files([
        os.path.join(CODEX_DIR, 'memories', '*.md'),
        os.path.join(CODEX_DIR, 'memories', '**', '*.md'),
        os.path.join(CODEX_DIR, 'memories_v2', '*.md'),
    ])
    cx_inst = os.path.join(CODEX_DIR, 'AGENTS.md')
    if cx or cx_mems or os.path.exists(cx_inst):
        info = {'installed': True, 'sessions': len(cx), 'memory_files_count': cx_mem_total, 'memory_files': cx_mems}
        if os.path.exists(cx_inst):
            info['instruction_file'] = short_path(cx_inst)
        if cx:
            dates = sorted(m.group(1) for f in cx for m in [re.search(r'rollout-(\d{4}-\d{2}-\d{2})', f)] if m)
            info['oldest'] = dates[0] if dates else None
            info['newest'] = dates[-1] if dates else None
        out['codex'] = info

    # Antigravity
    ag = antigravity_files()
    ag_mems, ag_mem_total = list_md_files([os.path.join(d, 'knowledge', '**', '*.md') for d in ANTIGRAVITY_DIRS])
    gem_inst = os.path.join(GEMINI_DIR, 'GEMINI.md')
    if ag or ag_mems or any(os.path.isdir(d) for d in ANTIGRAVITY_DIRS):
        info = {'installed': True, 'sessions': len(ag), 'memory_files_count': ag_mem_total, 'memory_files': ag_mems}
        if os.path.exists(gem_inst):
            info['instruction_file'] = short_path(gem_inst)
        if ag:
            info['oldest'] = dt.date.fromtimestamp(min(first_time(f) for f in ag)).isoformat()
            info['newest'] = dt.date.fromtimestamp(max(os.path.getmtime(f) for f in ag)).isoformat()
        out['antigravity'] = info

    # Gemini CLI
    gc = gemini_chats() + gemini_logs()
    if gc:
        times = sorted(os.path.getmtime(f) for f in gc)
        retention = '30d (default)'
        try:
            gset = json.load(open(os.path.join(GEMINI_DIR, 'settings.json')))
            retention = ((gset.get('general') or {}).get('sessionRetention') or {}).get('maxAge') or retention
        except (OSError, ValueError):
            pass
        info = {
            'installed': True, 'sessions': len(gc),
            'oldest': dt.date.fromtimestamp(times[0]).isoformat(),
            'newest': dt.date.fromtimestamp(times[-1]).isoformat(),
            'sessionRetention': retention,
        }
        if os.path.exists(gem_inst):
            info['instruction_file'] = short_path(gem_inst)
        out['gemini_cli'] = info

    # Saved monthly summaries & prior plans
    if os.path.isdir(SNAP_DIR):
        out['saved_months'] = sorted(f[:-5] for f in os.listdir(SNAP_DIR) if f.endswith('.json'))
    for f in sorted(glob.glob(os.path.join(STATE, 'history', '*.json'))):
        try:
            with open(f, encoding='utf-8') as fh:
                plan = json.load(fh).get('plan') or {}
        except (OSError, ValueError, AttributeError):
            continue
        if plan:
            out['saved_plans'].append({'for': plan.get('nextLabel'), 'file': short_path(f)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--period', help='YYYY-MM, YYYY, month (this month to date) or year (this year to date)')
    ap.add_argument('--detect', action='store_true', help='list AI tools, logs, memories and plans on this computer')
    ap.add_argument('--git', action='store_true', help='count your git commits too')
    ap.add_argument('--no-save', action='store_true', help="don't save month summaries")
    ap.add_argument('--skip-projects', default='', help='comma-separated project folder names to leave out')
    ap.add_argument('--count', action='append', default=[], metavar='WORDS', help='count your messages that contain these words; repeat for more, use | for or')
    ap.add_argument('--messages', metavar='FILE', help='also write your messages to FILE, one per line, leaving out skipped folders')
    ap.add_argument('--from', dest='saved', metavar='FILE', help='with --count: use a file --messages wrote, instead of reading the logs again')
    ap.add_argument('--chats', metavar='FILE', help='also write your biggest chats, and a sample of the rest, to FILE to label by topic')
    ap.add_argument('--themes', nargs=2, metavar=('CHATS', 'LABELS'), help='add up messages per theme from a --chats file and your labels')
    ap.add_argument('--timezone', help='home time zone, such as America/Los_Angeles')
    a = ap.parse_args()
    if a.detect:
        print(json.dumps(detect(), indent=1))
        return
    if a.themes:
        print(json.dumps(theme_shares(*a.themes), indent=1, ensure_ascii=False))
        return
    counters = [Counter(c) for c in a.count]
    count_note = 'Counts leave out messages over %d words because those are mostly pasted text.' % LONG
    if a.saved:
        if not counters:
            sys.exit('--from needs at least one --count')
        count_from(a.saved, counters)
        print(json.dumps({'counts': [c.result() for c in counters], 'notes': [count_note]}, indent=1, ensure_ascii=False))
        return
    global TZ
    tz_name = a.timezone or saved_timezone()
    if tz_name:
        TZ = load_timezone(tz_name)
    tz_name = tz_name or computer_timezone()
    now = dt.datetime.now().astimezone(TZ)
    kind, start, end, label = parse_period(a.period, now)
    skip = [x.strip() for x in a.skip_projects.split(',') if x.strip()]
    r = Reader(start, end, skip)
    r.counters = counters
    r.typed = [] if a.messages or a.chats else None
    src = {
        'claude_code': r.claude(),
        'codex': r.codex(),
        'antigravity': r.antigravity(),
        'gemini_cli': r.gemini_cli(),
    }

    if a.messages:
        r.notes.append('Your messages are in %s. Delete that file when you are done.' % write_messages(a.messages, r.typed))
    if a.chats:
        r.notes.append('%s lists %d of your %d chats to label by topic. Delete that file when you are done.' % write_chats(a.chats, r.typed))
    if a.count:
        print(json.dumps({
            'period': label, 'counts': [c.result() for c in r.counters],
            'notes': r.notes + ['Counts cover logs still on this computer.', count_note],
        }, indent=1, ensure_ascii=False))
        return

    months, used = {}, {}
    for mo in months_between(start, end):
        mine = {p: b for (m, p), b in r.b.items() if m == mo}
        live = dict(freeze_month(mine), timezone=tz_name) if mine else None
        if live:
            for p in skip:
                if p in live['projects']:
                    live['projects'][p]['phrases'] = {}
        if not a.no_save:
            forget_phrases(mo, skip)
        snap = load_snap(mo)
        if live and mo in r.typed_only:
            keep_details(snap, live)
        if live and not a.no_save:
            save_snap(mo, live)
        if saw_more(mo, snap, live, tz_name):
            months[mo], used[mo] = snap, 'saved summary (logs since deleted)'
        elif live:
            months[mo], used[mo] = live, 'logs'
    other_tz = [mo for mo, m in months.items() if m.get('timezone') and tz_name and m['timezone'] != tz_name]
    if other_tz:
        r.notes.append('Saved summaries for %s were counted in another time zone, so their days and hours may be shifted.' % ', '.join(other_tz))
    t = combine(months, skip)
    if t['old_format'] and skip:
        r.notes.append('Saved summaries for %s predate folder filtering, so skipped folders are still counted there.' % ', '.join(t['old_format']))
    days = t['days']
    busiest = max(days.items(), key=lambda kv: kv[1]) if days else None
    hmax = max(t['hours']) or 1
    span = (end.date() - start.date()).days + (0 if (end.hour, end.minute, end.second, end.microsecond) == (0, 0, 0, 0) else 1)
    res = {
        'period': {
            'kind': kind, 'label': label, 'start': start.date().isoformat(),
            'end': (end - dt.timedelta(seconds=1)).date().isoformat(),
            'to_date': end < (
                month_start(start.year + 1, 1) if kind == 'year' else
                month_start(start.year + (start.month == 12), start.month % 12 + 1)
            ),
            'days_in_period': span, 'timezone': tz_name,
        },
        'sources': src, 'months_from': used, 'logs_start': logs_start(months, start, r.earlier, skip),
        'totals': {
            'prompts_you_typed': t['prompts'], 'sessions': t['sessions'], 'active_days': len(days),
            'longest_streak_days': streak(days),
            'busiest_day': {'date': busiest[0], 'prompts': busiest[1]} if busiest else None,
            'by_agent': dict(t['agents'].most_common()),
        },
        'hours_0_to_100': [round(h / hmax * 100) for h in t['hours']],
        'peak_hour': t['hours'].index(max(t['hours'])) if t['prompts'] else None,
        'weekdays_mon_first': t['weekdays'],
        'by_month': {m: combine({m: months[m]}, skip)['prompts'] for m in sorted(months)} if kind == 'year' else None,
        'by_day': dict(sorted(days.items())) if kind == 'month' else None,
        'skills': [{'name': k, 'uses': v} for k, v in t['skills'].most_common(TOP['skills'])],
        'projects': [{
            'name': k, 'prompts': v, 'days': t['project_days'][k],
            'first': min(t['project_dates'][k], default=None), 'last': max(t['project_dates'][k], default=None),
        } for k, v in t['projects'].most_common(TOP['projects'])],
        'models_by_sessions': dict(sorted(((k, len(v)) for k, v in t['models'].items()), key=lambda kv: -kv[1])[:TOP['models']]),
        'repeated_phrases': [{'text': k, 'count': v} for k, v in t['phrases'].most_common(TOP['phrases']) if v >= 3],
        'longest_session': t['longest'],
        'first_prompt': {'date': r.first[0].strftime('%Y-%m-%d'), 'agent': r.first[2], 'text': r.first[1]} if r.first else None,
        'projects_skipped': skip,
        'notes': r.notes,
    }
    if a.git:
        try:
            res['git'] = git_commits(cwds_seen(start, skip) | r.cwds, start, end, skip)
        except FileNotFoundError:
            r.notes.append("git isn't installed, so commits weren't counted.")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
