#!/usr/bin/env python3
"""Check a Wrapped data file and build the page.

  build.py data.json            check, save to history, write ~/wrapped/wrapped-<period>.html
  build.py data.json --open     same, then open the page
  build.py data.json --check    only check it
  build.py --sample --open      build the example page (Sam)

The page is assets/template.html with only its wrap-data block replaced. Never edit the template's
code to fit the data: fix the data instead.
"""
import argparse, datetime as dt, html as html_lib, json, os, pathlib, re, shutil, subprocess, sys, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'assets', 'template.html')
STATE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'wrapped')
OUT_DIR = os.path.expanduser('~/wrapped')
BLOCK = re.compile(r'(<script type="application/json" id="wrap-data">)(.*?)(</script>)', re.S)
ICONS = {'bars', 'branch', 'list', 'cal', 'star', 'bolt', 'eye', 'pair', 'compass', 'sun'}
EMAIL_RE = re.compile(r'[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}\b')
PHONE_RE = re.compile(r'(?<![\w.-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})(?:[\s.-]?\d{2,4}){2,4}(?![\w-])')
SECRET_RE = re.compile(
    r'\b(?:[sr]k|pk)[-_](?:live|test|proj|ant|svcacct|admin|or)[-_][\w-]{10,}|\bsk-(?=\w*\d)[A-Za-z0-9]{20,}'  # Stripe, OpenAI, Anthropic
    r'|\bgh[pousr]_[A-Za-z0-9]{16,}|\bgithub_pat_\w{16,}|\bglpat-[\w-]{16,}|\bxox[a-z]-[\w-]{10,}'  # GitHub, GitLab, Slack
    r'|\bnpm_[A-Za-z0-9]{24,}|\bhf_[A-Za-z0-9]{24,}|\bAIza[\w-]{30,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'  # npm, Hugging Face, Google, AWS
    r'|\beyJ[\w-]{10,}\.eyJ[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY')
# what each field must be, so a mistake gets a clear message
SHAPES = {dict: ('numbers', 'quote', 'signature', 'promotion', 'code', 'partner', 'skills', 'unfinished', 'unnoticed', 'wrap', 'plan', 'energy'),
          list: ('sources', 'themes', 'moves', 'awards', 'flex', 'automate')}
ITEMS = ('themes', 'moves', 'awards', 'flex', 'automate', 'numbers.tiles', 'code.series', 'code.top', 'skills.top', 'unfinished.items',
         'unnoticed.groups', 'plan.bets', 'plan.start.steps')
NUMBERS = ('themes.share', 'code.series.value', 'code.top.commits', 'skills.top.uses')


def template():
    with open(TEMPLATE, encoding='utf-8') as fh:
        return fh.read()


def template_data():
    return json.loads(BLOCK.search(template()).group(2))


def private_things(s):
    """What in this text should never be on a page."""
    out = ['an email address'] if EMAIL_RE.search(s) else []
    for m in PHONE_RE.finditer(s):
        groups = re.findall(r'\d+', m.group())
        years = all(re.fullmatch(r'(?:19|20)\d\d', g) for g in groups)
        date = re.match(r'(?:19|20)\d\d[-. ]\d\d[-. ]\d\d(?!\d)', m.group())
        if 10 <= len(''.join(groups)) <= 15 and not years and not date:
            out.append('what looks like a phone number')
            break
    return out + (['what looks like a secret key'] if SECRET_RE.search(s) else [])


def private_folder(path):
    """A folder only you can open."""
    os.makedirs(path, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def private_file(path):
    """Open a file for writing that only you can read."""
    fh = os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8', errors='replace')
    try:
        os.chmod(path, 0o600)  # in case it was there already
    except OSError:
        pass
    return fh


def find(d, path):
    """Every value at a path like plan.bets.title, looking inside lists."""
    out = [d]
    for k in path.split('.'):
        out = [y for x in out for y in (x if isinstance(x, list) else [x]) if isinstance(y, dict)]
        out = [x[k] for x in out if x.get(k) is not None]
    return out


def check_shapes(d):
    if not isinstance(d, dict):
        return ['the file must hold one JSON object']
    err = []
    for kind, keys in SHAPES.items():
        err += ['"%s" must be %s' % (k, 'an object {...}' if kind is dict else 'a list [...]') for k in keys if (d.get(k) or d.get(k) in ([], {})) and not isinstance(d[k], kind)]
    if any(not isinstance(x, dict) for x in find(d, 'plan.start')):
        err.append('"plan.start" must be an object {...}')
    for path in ITEMS:
        if any(not isinstance(v, list) or any(not isinstance(x, dict) for x in v) for v in find(d, path)):
            err.append('"%s" must be a list of objects [{...}]' % path)
    if err:
        return err
    values = [(p, v) for p in NUMBERS for v in find(d, p)]
    values += [('flex.series.value', v) for f in find(d, 'flex') for x in f if x.get('kind') == 'chart' for v in find(x, 'series.value')]
    for p, v in values + [('signature.count', v) for v in find(d, 'signature.count')]:
        try:
            float(v)
        except (TypeError, ValueError):
            err.append('%s must be a plain number like 1204, not "%s"' % (p, v))
    return err


def slug(d):
    if d.get('kind') == 'month':
        try:
            return dt.datetime.strptime(d['label'], '%B %Y').strftime('%Y-%m')
        except (KeyError, ValueError, TypeError):
            pass
    return str(d.get('year') or d.get('label') or 'wrapped')


def strings(v, path=''):
    if isinstance(v, str):
        yield path, v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from strings(x, path + '.' + k if path else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from strings(x, '%s[%d]' % (path, i))


def check(d):
    """Return (errors, warnings). Errors stop the build."""
    err, warn = check_shapes(d), []
    if err:
        return err, warn
    for k in ('name', 'kind', 'label', 'year'):
        if not d.get(k):
            err.append('missing "%s"' % k)
    if d.get('kind') not in ('month', 'year'):
        err.append('"kind" must be "month" or "year"')
    if d.get('kind') == 'month' and not re.fullmatch(r'\d{4}-\d{2}', slug(d)):  # else it would save over the year
        err.append('for a month, "label" must look like "December 2026"')
    if d.get('year') and not re.fullmatch(r'\d{4}', str(d['year'])):  # it names the files, so nothing else is allowed
        err.append('"year" must be 4 digits, like 2026')
    if d.get('source') == 'sample':
        warn.append('"source" is "sample": the page will show the example badge. Use "personal".')
    if d.get('scope') and d['scope'] not in ('work only', 'work and personal'):
        warn.append('"scope" should be "work only" or "work and personal"')
    known = set(template_data()) | {'scope'}
    extra = sorted(set(d) - known)
    if extra:
        warn.append('these fields have no card and will be ignored: ' + ', '.join(extra))
    n = d.get('numbers') or {}
    if n:
        if len(n.get('tiles') or []) not in (0, 4):
            warn.append('numbers.tiles shows best with exactly 4 tiles')
        h = n.get('hours')
        if h is not None and (not isinstance(h, list) or len(h) != 24 or any(not isinstance(x, (int, float)) or x < 0 or x > 100 for x in h)):
            err.append('numbers.hours must be 24 numbers from 0 to 100')
    th = d.get('themes') or []
    if th and abs(sum(float(t.get('share') or 0) for t in th) - 100) > 2:
        warn.append('themes shares add up to %s, not 100' % sum(float(t.get('share') or 0) for t in th))
    q = str((d.get('quote') or {}).get('text') or '')
    if len(q.split()) > 20:
        warn.append('quote is %d words; keep it under 20' % len(q.split()))
    for k, mx in (('moves', 4), ('awards', 3), ('automate', 3), ('themes', 5)):
        if len(d.get(k) or []) > mx:
            warn.append('%s has %d items; only the first %d show' % (k, len(d[k]), mx))
    if (d.get('skills') or {}).get('top') and d.get('flex'):
        warn.append('flex only shows when skills is empty. Keep the better one')
    if len(d.get('flex') or []) > 1:
        warn.append('flex has %d cards; only the first shows' % len(d['flex']))
    code = d.get('code') or {}
    if code:
        if not code.get('title') or not isinstance(code.get('commits'), int):
            err.append('code needs a "title" and "commits" as a whole number')
        if len(code.get('series') or []) > 12:
            warn.append('code.series has %d bars; only the first 12 show' % len(code['series']))
        if len(code.get('top') or []) > 4:
            warn.append('code.top has %d repos; only the first 4 show' % len(code['top']))
    for f in d.get('flex') or []:
        if f.get('kind') not in ('chart', 'list', 'stat'):
            err.append('flex card "%s" needs kind chart, list or stat' % f.get('title'))
        if f.get('icon') and f['icon'] not in ICONS:
            warn.append('flex icon "%s" is not one of %s' % (f['icon'], ', '.join(sorted(ICONS))))
    uf = d.get('unfinished') or {}
    for i, it in enumerate(uf.get('items') or []):
        if not it.get('title') or it.get('status') not in ('done', 'progress', 'dropped', 'quiet'):
            err.append('unfinished.items[%d] needs a "title", and a status of done, progress, dropped or quiet' % i)
    if len(uf.get('items') or []) > 5:
        warn.append('unfinished.items has %d items; only the first 5 show' % len(uf['items']))
    en = d.get('energy') or {}
    if en:
        for ek in ('gave', 'drained'):
            if len(en.get(ek) or []) > 4:
                warn.append('energy.%s has %d items; only the first 4 show' % (ek, len(en[ek])))
    pl = d.get('plan') or {}
    if pl:
        goal = pl.get('goal')
        if goal and (not isinstance(goal, dict) or not goal.get('text') or goal.get('source') not in ('you', 'guess')):
            err.append('plan.goal must be {"text": "...", "source": "you" or "guess"}')
        elif not goal:
            warn.append('no plan.goal: the plan should start from what they want')
        steps = (pl.get('start') or {}).get('steps') or []
        if not steps:
            warn.append('no plan.start.steps: the last card should say what to do first')
        if len(steps) > 4:
            warn.append('plan.start.steps has %d items; only the first 4 show' % len(steps))
        for i, x in enumerate(steps):
            if not x.get('when') or not x.get('task'):
                err.append('plan.start.steps[%d] needs "when" and "task"' % i)
        if len(pl.get('bets') or []) > 3:
            warn.append('plan.bets has %d items; only the first 3 show' % len(pl['bets']))
        if len(pl.get('stop') or []) > 3:
            warn.append('plan.stop has %d items; only the first 3 show' % len(pl['stop']))
        if len(pl.get('habits') or []) > 3:
            warn.append('plan.habits has %d items; only the first 3 show' % len(pl['habits']))
        for i, b in enumerate(pl.get('bets') or []):
            if not b.get('title'):
                err.append('plan.bets[%d] is missing "title"' % i)
            if not b.get('milestone'):
                warn.append('plan.bets[%d] has no concrete milestone' % i)
    for path, s in strings(d):
        for what in private_things(s):
            err.append('%s contains %s. Take it out.' % (path, what))
    if not pl:
        warn.append('no plan: the page will only look back')
    return err, warn


def build(d, out):
    html = template()
    blob = json.dumps(d, indent=1, ensure_ascii=False).replace('<', '\\u003c')  # so no text can end or break the data block
    html = BLOCK.sub(lambda m: m.group(1) + '\n' + blob + '\n' + m.group(3), html, count=1)
    title = 'Example Wrapped' if d.get('source') == 'sample' else "%s's %s Wrapped" % (d.get('name') or 'Your', d.get('label'))
    html = html.replace('<title>Wrapped</title>', '<title>%s</title>' % html_lib.escape(title), 1)
    out_dir = os.path.dirname(os.path.abspath(out))
    if out_dir == os.path.abspath(OUT_DIR):
        private_folder(out_dir)
    else:
        os.makedirs(out_dir, exist_ok=True)
    with private_file(out) as fh:
        fh.write(html)
    thumb = os.path.join(HERE, '..', 'assets', 'thumb.png')
    if os.path.exists(thumb) and not os.path.exists(os.path.join(out_dir, 'thumb.png')):
        shutil.copy(thumb, out_dir)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('data', nargs='?', help='the Wrapped data file (JSON)')
    ap.add_argument('--out', help='where to write the page')
    ap.add_argument('--open', action='store_true', help='open the page when it is built')
    ap.add_argument('--check', action='store_true', help='only check the data')
    ap.add_argument('--sample', action='store_true', help='build the example page')
    ap.add_argument('--no-save', action='store_true', help="don't save the data to history")
    a = ap.parse_args()
    for o in (sys.stdout, sys.stderr):  # Windows can't print emoji otherwise
        if hasattr(o, 'reconfigure'):
            o.reconfigure(encoding='utf-8', errors='replace')
    if a.sample:
        d = template_data()
    elif a.data:
        try:
            with open(a.data, encoding='utf-8') as fh:
                d = json.load(fh)
        except (OSError, ValueError) as e:
            sys.exit('Could not read %s: %s' % (a.data, e))
    else:
        ap.error('give a data file or --sample')
    err, warn = check(d) if not a.sample else ([], [])
    for w in warn:
        print('warning:', w)
    if err:
        for e in err:
            print('error:', e)
        sys.exit(1)
    if a.check:
        print('ok')
        return
    out = os.path.expanduser(a.out) if a.out else os.path.join(OUT_DIR, 'wrapped-%s.html' % ('example' if a.sample else slug(d)))
    if not a.sample and not a.no_save:
        hist = os.path.join(STATE, 'history', slug(d) + '.json')
        for folder in (STATE, os.path.dirname(hist)):
            private_folder(folder)
        with private_file(hist) as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
        print('saved', hist)
    build(d, out)
    print('built', out)
    if a.open:
        if sys.platform == 'darwin':
            subprocess.run(['open', out])
        else:
            webbrowser.open(pathlib.Path(out).resolve().as_uri())


if __name__ == '__main__':
    main()
