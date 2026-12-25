#!/usr/bin/env python3
"""Count what you did with your coding agents in a period, from the logs on this computer.

Reads Claude Code (~/.claude/projects) and Codex (~/.codex/sessions, archived_sessions) logs,
read-only, and prints one JSON summary. Nothing leaves the machine.

Every run also saves a small summary of each month it reads to ~/.config/wrapped/history/sessions/,
so a month stays countable after the agent deletes its logs (Claude Code deletes them after
30 days by default). Saved months are split by project folder and hold counts, folder names,
skill names, model names, random session IDs and short phrases (2 to 6 words) you typed 3+ times.
Never full prompts.

  sessions.py --detect                 what is on this computer, and how far back it goes
  sessions.py --period 2026-12         one month (month to date if it is this month)
  sessions.py --period 2026            one year (year to date if it is this year)
  sessions.py --period 2026 --git      also count your git commits in the repos you worked in
  sessions.py --period 2026 --skip-projects family,taxes
                                       leave personal folders out (work-only mode)
"""
import argparse, calendar, collections, datetime as dt, glob, json, os, re, subprocess, sys

HOME = os.path.expanduser('~')
CLAUDE_DIR = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(HOME, '.claude')
CODEX_DIR = os.environ.get('CODEX_HOME') or os.path.join(HOME, '.codex')
STATE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(HOME, '.config'), 'wrapped')
SNAP_DIR = os.path.join(STATE, 'history', 'sessions')
BUILTIN_CMDS = {'clear', 'compact', 'model', 'config', 'help', 'login', 'logout', 'resume', 'mcp', 'init', 'cost',
                'status', 'exit', 'permissions', 'context', 'agents', 'plugin', 'plugins', 'hooks', 'memory', 'doctor',
                'add-dir', 'bug', 'feedback', 'vim', 'terminal-setup', 'ide', 'export', 'rewind', 'fast', 'effort',
                'output-style', 'statusline', 'usage', 'upgrade', 'release-notes', 'theme', 'privacy-settings', 'todos',
                'loop', 'schedule', 'review', 'security-review', 'skills', 'tasks', 'btw', 'insights'}
TEMP_DIRS = ('/tmp/', '/private/tmp/', '/var/folders/', '/private/var/folders/')  # test runs and scripted agents
TOP = {'skills': 15, 'projects': 12, 'models': 6, 'phrases': 25}


def local(ts):
    """ISO timestamp -> local datetime."""
    try:
        return dt.datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone()
    except Exception:
        return None


def phrase(text):
    t = re.sub(r'[^\w\s\'’-]', ' ', text.lower()).split()
    return ' '.join(t) if 2 <= len(t) <= 6 else None


# ---------------------------------------------------------------- one month's bucket
def new_bucket():
    return {'prompts': 0, 'sessions': set(), 'days': collections.Counter(), 'hours': [0] * 24, 'weekdays': [0] * 7,
            'agents': collections.Counter(), 'skills': collections.Counter(), 'projects': collections.Counter(),
            'models': collections.defaultdict(set),
            'phrases': collections.Counter(), 'session_prompts': collections.Counter(), 'session_info': {}}


class Reader:
    def __init__(self, start, end, skip=()):
        self.start, self.end, self.skip = start, end, set(skip)
        self.b = collections.defaultdict(new_bucket)
        self.seen = set()
        self.first = None
        self.notes = []

    def inside(self, t):
        return t is not None and self.start <= t < self.end

    def prompt(self, agent, sid, t, text, cwd):
        if not self.inside(t) or (cwd or '').startswith(TEMP_DIRS):
            return
        project = proj(cwd)
        key = (agent, sid, t.isoformat())
        if key in self.seen:
            return
        self.seen.add(key)
        b = self.b[(t.strftime('%Y-%m'), project)]
        day = t.strftime('%Y-%m-%d')
        b['prompts'] += 1
        b['sessions'].add(agent + ':' + sid)
        b['days'][day] += 1
        b['hours'][t.hour] += 1
        b['weekdays'][t.weekday()] += 1
        b['agents'][agent] += 1
        p = phrase(text) if text and not text.startswith('[') else None
        if p:
            b['phrases'][p] += 1
        s = agent + ':' + sid
        b['session_prompts'][s] += 1
        info = b['session_info'].setdefault(s, {'project': project, 'agent': agent, 'start': t, 'end': t})
        info['start'], info['end'] = min(info['start'], t), max(info['end'], t)
        if text and not text.startswith('[') and project not in self.skip and (self.first is None or t < self.first[0]):
            self.first = (t, text.strip()[:160], agent)

    def skill(self, t, name, cwd):
        if self.inside(t) and name and not (cwd or '').startswith(TEMP_DIRS):
            self.b[(t.strftime('%Y-%m'), proj(cwd))]['skills'][name.strip().lstrip('/')] += 1

    def model(self, t, name, cwd, sid):
        if self.inside(t) and name and not name.startswith('<') and not (cwd or '').startswith(TEMP_DIRS):
            self.b[(t.strftime('%Y-%m'), proj(cwd))]['models'][name].add(sid)

    # ------------------------------------------------------------ Claude Code
    def claude(self):
        root = os.path.join(CLAUDE_DIR, 'projects')
        files = [f for f in glob.glob(os.path.join(root, '*', '*.jsonl'))]
        stats = {'files': len(files), 'read': 0}
        for f in files:
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    continue
                stats['read'] += 1
                with open(f, encoding='utf-8', errors='replace') as fh:
                    for line in fh:
                        if '"type":"user"' in line[:4000] or ('"type":"user"' in line and len(line) < 200000):
                            self._cc_user(line)
                        elif '"type":"assistant"' in line:
                            self._cc_asst(line)
            except OSError:
                continue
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
        text = c.strip()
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
        if mid and ('m', mid) not in self.seen:
            self.seen.add(('m', mid))
            self.model(t, msg.get('model'), d.get('cwd'), 'cc:' + str(d.get('sessionId')))
        for x in msg.get('content') or []:
            if isinstance(x, dict) and x.get('type') == 'tool_use' and x.get('name') == 'Skill':
                key = ('s', x.get('id'))
                if key not in self.seen:
                    self.seen.add(key)
                    self.skill(t, (x.get('input') or {}).get('skill'), d.get('cwd'))

    # ------------------------------------------------------------ Codex
    def codex(self):
        files = glob.glob(os.path.join(CODEX_DIR, 'sessions', '**', '*.jsonl'), recursive=True)
        arch = glob.glob(os.path.join(CODEX_DIR, 'archived_sessions', '*.jsonl*'))
        stats = {'files': len(files) + len(arch), 'read': 0}
        for f in files + arch:
            m = re.search(r'rollout-(\d{4})-(\d{2})-(\d{2})', f)
            try:
                if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < self.start:
                    continue
                if m and dt.datetime(*map(int, m.groups())).astimezone() >= self.end:
                    continue
                lines = self._open(f)
                if lines is None:
                    continue
                stats['read'] += 1
                self._codex_file(lines)
            except OSError:
                continue
        return stats

    def _open(self, f):
        if not f.endswith('.zst'):
            return open(f, encoding='utf-8', errors='replace')
        try:
            from compression import zstd  # Python 3.14+
            return zstd.open(f, 'rt', encoding='utf-8', errors='replace')
        except ImportError:
            pass
        try:
            out = subprocess.run(['zstd', '-dc', f], capture_output=True, timeout=60).stdout
            return out.decode('utf-8', 'replace').splitlines()
        except (OSError, subprocess.SubprocessError):
            if 'zstd' not in ' '.join(self.notes):
                self.notes.append('Skipped archived Codex sessions: install zstd (brew install zstd) to read them.')
            return None

    def _codex_file(self, lines):
        sid, cwd, model = None, None, None
        with_close = hasattr(lines, 'close')
        try:
            for line in lines:
                if '"session_meta"' in line[:200]:
                    try:
                        p = json.loads(line)['payload']
                    except (ValueError, KeyError):
                        return
                    if p.get('parent_thread_id') or isinstance(p.get('source'), dict) or p.get('source') == 'exec':
                        return  # a subagent, a reviewer, or a script running codex exec: not you
                    sid, cwd = p.get('id'), p.get('cwd')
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
                    if text.startswith('<skill>'):
                        m = re.search(r'<name>([^<]+)</name>', text)
                        self.skill(t, m and m.group(1), cwd)
                        continue
                    if text.startswith('# Files mentioned by the user'):
                        m = re.search(r'## My request for Codex:\s*(.*)', text, re.S)
                        text = m.group(1).strip() if m else '[files]'
                    if not text or text.startswith('<') or text.startswith('# AGENTS.md'):
                        continue
                    self.prompt('Codex', sid or 'unknown', t, text, cwd)
        finally:
            if with_close:
                lines.close()


# ---------------------------------------------------------------- saving and merging months
def proj(cwd):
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
        longest = {'prompts': n, 'agent': i['agent'], 'project': i['project'], 'date': i['start'].strftime('%Y-%m-%d'),
                   'days_open': (i['end'].date() - i['start'].date()).days + 1}
    return {'prompts': b['prompts'], 'sessions': sorted(b['sessions']), 'days': dict(b['days']), 'hours': b['hours'],
            'weekdays': b['weekdays'], 'agents': dict(b['agents']), 'skills': dict(b['skills']),
            'models': {k: sorted(v) for k, v in b['models'].items()}, 'phrases': {k: v for k, v in b['phrases'].items() if v >= 3},
            'longest_session': longest}


def load_snap(month):
    try:
        with open(os.path.join(SNAP_DIR, month + '.json')) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def save_snap(month, fb):
    old = load_snap(month)
    if old and old.get('v') == fb.get('v') and old.get('prompts', 0) > fb['prompts']:
        return 'kept'  # an earlier read saw more of this month than is left on disk
    os.makedirs(SNAP_DIR, exist_ok=True)
    fb = dict(fb, saved=dt.datetime.now().astimezone().isoformat(timespec='seconds'))
    with open(os.path.join(SNAP_DIR, month + '.json'), 'w') as fh:
        json.dump(fb, fh)
    return 'saved'


def months_between(start, end):
    y, m = start.year, start.month
    while dt.datetime(y, m, 1).astimezone() < end:
        yield '%04d-%02d' % (y, m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def combine(months, skip=()):
    tot = {'prompts': 0, 'sessions': 0, 'days': collections.Counter(), 'hours': [0] * 24, 'weekdays': [0] * 7,
           'agents': collections.Counter(), 'skills': collections.Counter(), 'projects': collections.Counter(),
           'project_days': collections.Counter(), 'models': collections.defaultdict(set), 'phrases': collections.Counter(),
           'longest': None, 'old_format': [], 'session_ids': set()}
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
    if True:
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
        ls = fb.get('longest_session')
        if ls and (not tot['longest'] or ls['prompts'] > tot['longest']['prompts']):
            tot['longest'] = ls


def streak(days):
    ds = sorted(dt.date.fromisoformat(d) for d in days)
    best = run = 0
    for i, d in enumerate(ds):
        run = run + 1 if i and (d - ds[i - 1]).days == 1 else 1
        best = max(best, run)
    return best


# ---------------------------------------------------------------- git
def git_commits(projects_cwds, start, end):
    email = subprocess.run(['git', 'config', '--global', 'user.email'], capture_output=True, text=True).stdout.strip()
    tops = set()
    for cwd in projects_cwds:
        if os.path.isdir(cwd):
            r = subprocess.run(['git', '-C', cwd, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
            if r.returncode == 0:
                tops.add(r.stdout.strip())
    by_month, by_repo = collections.Counter(), collections.Counter()
    for top in tops:
        me = subprocess.run(['git', '-C', top, 'config', 'user.email'], capture_output=True, text=True).stdout.strip() or email
        if not me:
            continue
        r = subprocess.run(['git', '-C', top, 'log', '--all', '--no-merges', '--author=' + me,
                            '--since=' + start.isoformat(), '--until=' + end.isoformat(), '--format=%ad',
                            '--date=format:%Y-%m'], capture_output=True, text=True)
        for m in r.stdout.split():
            by_month[m] += 1
            by_repo[os.path.basename(top)] += 1
    return {'commits': sum(by_month.values()), 'repos': len([r for r in by_repo if by_repo[r]]),
            'by_month': dict(sorted(by_month.items())), 'top_repos': by_repo.most_common(5)}


def cwds_seen(start, skip=()):
    """Working folders from recent sessions, for the git count."""
    out = set()
    skip_set = set(skip)
    for f in glob.glob(os.path.join(CLAUDE_DIR, 'projects', '*', '*.jsonl')):
        if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < start:
            continue
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                m = re.search(r'"cwd":"([^"]+)"', line[:3000])
                if m:
                    if proj(m.group(1)) not in skip_set:
                        out.add(m.group(1))
                    break
    codex_files = (
        glob.glob(os.path.join(CODEX_DIR, 'sessions', '**', '*.jsonl'), recursive=True)
        + glob.glob(os.path.join(CODEX_DIR, 'archived_sessions', '*.jsonl'))
    )
    for f in codex_files:
        if dt.datetime.fromtimestamp(os.path.getmtime(f)).astimezone() < start:
            continue
        with open(f, encoding='utf-8', errors='replace') as fh:
            m = re.search(r'"cwd":"([^"]+)"', fh.readline())
            if m and proj(m.group(1)) not in skip_set:
                out.add(m.group(1))
    return out


# ---------------------------------------------------------------- periods
def parse_period(s, now):
    tz = now.tzinfo
    if s in (None, 'month', 'mtd'):
        s = now.strftime('%Y-%m')
    if s in ('year', 'ytd'):
        s = str(now.year)
    if re.fullmatch(r'\d{4}', s):
        y = int(s)
        start = dt.datetime(y, 1, 1, tzinfo=tz)
        end = min(dt.datetime(y + 1, 1, 1, tzinfo=tz), now)
        return 'year', start, end, str(y)
    if re.fullmatch(r'\d{4}-\d{2}', s):
        y, m = map(int, s.split('-'))
        start = dt.datetime(y, m, 1, tzinfo=tz)
        nxt = dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=tz)
        end = min(nxt, now)
        return 'month', start, end, start.strftime('%B %Y')
    sys.exit('period must be YYYY, YYYY-MM, month or year')


def detect():
    out = {'claude_code': None, 'codex': None, 'saved_months': [], 'config': os.path.exists(os.path.join(STATE, 'config.md'))}
    cc = glob.glob(os.path.join(CLAUDE_DIR, 'projects', '*', '*.jsonl'))
    if cc:
        times = sorted(os.path.getmtime(f) for f in cc)
        keep = None
        try:
            with open(os.path.join(CLAUDE_DIR, 'settings.json')) as fh:
                keep = json.load(fh).get('cleanupPeriodDays')
        except (OSError, ValueError):
            pass
        out['claude_code'] = {'sessions': len(cc), 'oldest': dt.date.fromtimestamp(times[0]).isoformat(),
                              'newest': dt.date.fromtimestamp(times[-1]).isoformat(),
                              'cleanupPeriodDays': keep if keep is not None else '30 (default)',
                              'keeps_a_year': bool(keep and keep >= 366),
                              'days_of_logs': (dt.date.today() - dt.date.fromtimestamp(times[0])).days}
    cx = glob.glob(os.path.join(CODEX_DIR, 'sessions', '**', '*.jsonl'), recursive=True) + \
        glob.glob(os.path.join(CODEX_DIR, 'archived_sessions', '*.jsonl*'))
    if cx:
        dates = sorted(m.group(1) for f in cx for m in [re.search(r'rollout-(\d{4}-\d{2}-\d{2})', f)] if m)
        out['codex'] = {'sessions': len(cx), 'oldest': dates[0] if dates else None, 'newest': dates[-1] if dates else None}
    if os.path.isdir(SNAP_DIR):
        out['saved_months'] = sorted(f[:-5] for f in os.listdir(SNAP_DIR) if f.endswith('.json'))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--period', help='YYYY-MM, YYYY, month (this month to date) or year (this year to date)')
    ap.add_argument('--detect', action='store_true', help='list what is on this computer')
    ap.add_argument('--git', action='store_true', help='count your git commits too')
    ap.add_argument('--no-save', action='store_true', help="don't save month summaries")
    ap.add_argument('--skip-projects', default='', help='comma-separated project folder names to leave out (e.g. personal folders in work-only mode)')
    a = ap.parse_args()
    if a.detect:
        print(json.dumps(detect(), indent=1))
        return
    now = dt.datetime.now().astimezone()
    kind, start, end, label = parse_period(a.period, now)
    skip = [x.strip() for x in a.skip_projects.split(',') if x.strip()]
    r = Reader(start, end, skip)
    src = {'claude_code': r.claude(), 'codex': r.codex()}

    months, used = {}, {}
    for mo in months_between(start, end):
        mine = {p: b for (m, p), b in r.b.items() if m == mo}
        live = freeze_month(mine) if mine else None
        snap = load_snap(mo)
        if live and not a.no_save:
            save_snap(mo, live)
        if snap and (not live or (snap.get('v') == live['v'] and snap['prompts'] > live['prompts'])):
            months[mo], used[mo] = snap, 'saved summary (logs since deleted)'
        elif live:
            months[mo], used[mo] = live, 'logs'
    t = combine(months, skip)
    if t['old_format'] and skip:
        r.notes.append('Saved summaries for %s predate folder filtering, so skipped folders are still counted there.' % ', '.join(t['old_format']))
    days = t['days']
    busiest = max(days.items(), key=lambda kv: kv[1]) if days else None
    hmax = max(t['hours']) or 1
    span = (end.date() - start.date()).days + (0 if (end.hour, end.minute, end.second, end.microsecond) == (0, 0, 0, 0) else 1)
    res = {
        'period': {'kind': kind, 'label': label, 'start': start.date().isoformat(),
                   'end': (end - dt.timedelta(seconds=1)).date().isoformat(), 'to_date': end < (
                       dt.datetime(start.year + 1, 1, 1, tzinfo=start.tzinfo) if kind == 'year' else
                       dt.datetime(start.year + (start.month == 12), start.month % 12 + 1, 1, tzinfo=start.tzinfo)),
                   'days_in_period': span},
        'sources': src, 'months_from': used,
        'totals': {'prompts_you_typed': t['prompts'], 'sessions': t['sessions'], 'active_days': len(days),
                   'longest_streak_days': streak(days),
                   'busiest_day': {'date': busiest[0], 'prompts': busiest[1]} if busiest else None,
                   'by_agent': dict(t['agents'].most_common())},
        'hours_0_to_100': [round(h / hmax * 100) for h in t['hours']],
        'peak_hour': t['hours'].index(max(t['hours'])) if t['prompts'] else None,
        'weekdays_mon_first': t['weekdays'],
        'by_month': {m: combine({m: months[m]}, skip)['prompts'] for m in sorted(months)} if kind == 'year' else None,
        'by_day': dict(sorted(days.items())) if kind == 'month' else None,
        'skills': [{'name': k, 'uses': v} for k, v in t['skills'].most_common(TOP['skills'])],
        'skills_used': sorted(t['skills']),
        'projects': [{'name': k, 'prompts': v, 'days': t['project_days'][k]} for k, v in t['projects'].most_common(TOP['projects'])],
        'models_by_sessions': dict(sorted(((k, len(v)) for k, v in t['models'].items()), key=lambda kv: -kv[1])[:TOP['models']]),
        'repeated_phrases': [{'text': k, 'count': v} for k, v in t['phrases'].most_common(TOP['phrases']) if v >= 3],
        'longest_session': t['longest'],
        'first_prompt': {'date': r.first[0].strftime('%Y-%m-%d'), 'agent': r.first[2], 'text': r.first[1]} if r.first else None,
        'projects_skipped': skip,
        'notes': r.notes,
    }
    if a.git:
        res['git'] = git_commits(cwds_seen(start, skip), start, end)
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
