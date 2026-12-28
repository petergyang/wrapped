#!/usr/bin/env python3
"""Check a Wrapped data file, build the visual HTML page, and export the editable Markdown plan.

  build.py data.json            check, save to history, write ~/wrapped/wrapped-<period>.html + plan-<next>.md
  build.py data.json --open     same, then open the page
  build.py data.json --check    only check it
  build.py --sample --open      build the example page (Sam)

The page is assets/template.html with only its wrap-data block replaced. Never edit the template's
code to fit the data: fix the data instead.
"""
import argparse, datetime as dt, html as html_lib, json, os, re, shutil, subprocess, sys, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'assets', 'template.html')
STATE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'wrapped')
OUT_DIR = os.path.expanduser('~/wrapped')
BLOCK = re.compile(r'(<script type="application/json" id="wrap-data">)(.*?)(</script>)', re.S)
ICONS = {'bars', 'branch', 'list', 'cal', 'star', 'bolt', 'eye', 'pair', 'compass', 'sun'}
PRIVATE = [
    (re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+'), 'an email address'),
    (re.compile(r'(?<!\d)(?!\d{4}-\d{2}-\d{2}\b)(\+?\d[\d\s().-]{8,}\d)(?!\d)'), 'what looks like a phone number'),
    (re.compile(r'(?i)\b(sk|pk|ghp|xox[bp])[-_][A-Za-z0-9]{12,}'), 'what looks like a secret key'),
]


def template_data():
    return json.loads(BLOCK.search(open(TEMPLATE, encoding='utf-8').read()).group(2))


def slug(d):
    if d.get('kind') == 'month':
        try:
            return dt.datetime.strptime(d['label'], '%B %Y').strftime('%Y-%m')
        except (KeyError, ValueError):
            pass
    return str(d.get('year') or d.get('label') or 'wrapped')


def next_slug(d):
    s = slug(d)
    if re.fullmatch(r'\d{4}', s):
        return str(int(s) + 1)
    if re.fullmatch(r'\d{4}-\d{2}', s):
        y, m = map(int, s.split('-'))
        return '%04d-%02d' % (y + (m == 12), m % 12 + 1)
    return s + '-next'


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
    err, warn = [], []
    for k in ('name', 'kind', 'label', 'year'):
        if not d.get(k):
            err.append('missing "%s"' % k)
    if d.get('kind') not in ('month', 'year'):
        err.append('"kind" must be "month" or "year"')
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
        if h is not None and (len(h) != 24 or any(not isinstance(x, (int, float)) or x < 0 or x > 100 for x in h)):
            err.append('numbers.hours must be 24 numbers from 0 to 100')
    th = d.get('themes') or []
    if th and abs(sum(float(t.get('share') or 0) for t in th) - 100) > 2:
        warn.append('themes shares add up to %s, not 100' % sum(float(t.get('share') or 0) for t in th))
    q = (d.get('quote') or {}).get('text') or ''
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
        if len(pl.get('stop') or []) > 4:
            warn.append('plan.stop has %d items; only the first 4 show' % len(pl['stop']))
        if len(pl.get('habits') or []) > 3:
            warn.append('plan.habits has %d items; only the first 3 show' % len(pl['habits']))
        for i, b in enumerate(pl.get('bets') or []):
            if not b.get('title'):
                err.append('plan.bets[%d] is missing "title"' % i)
            if not b.get('milestone'):
                warn.append('plan.bets[%d] has no concrete milestone' % i)
    for path, s in strings(d):
        for rx, what in PRIVATE:
            if rx.search(s):
                err.append('%s contains %s. Take it out.' % (path, what))
    if not pl:
        warn.append('no plan: the page will only look back')
    return err, warn


def render_plan_md(d):
    pl = d.get('plan') or {}
    en = d.get('energy') or {}
    au = d.get('automate') or []
    goal, start = pl.get('goal') or {}, pl.get('start') or {}
    if not (pl or en or au):
        return None
    name = d.get('name') or 'Your'
    prefix = "%s's " % name if name and name != 'You' else ''
    next_label = pl.get('nextLabel') or next_slug(d)
    lines = [
        '# %s%s Plan' % (prefix, next_label),
        '',
        '> Built from your %s Wrapped (%s). Edit it however you like. Future `/wrapped` runs read this file to check progress.' % (
            d.get('label') or '', d.get('period') or ''
        ),
    ]
    if goal.get('text'):
        lines += ['', '**Goal%s:** %s' % (' (my guess)' if goal.get('source') == 'guess' else '', goal['text'])]
    if pl.get('loves'):
        lines += ['', '**What I love doing:** %s' % pl['loves']]
    if pl.get('theme'):
        lines += ['', '**Theme:** %s' % pl['theme']]
    if pl.get('line'):
        lines += ['', pl['line']]
    if pl.get('bets'):
        lines += ['', '## Big Bets', '']
        for b in pl['bets']:
            row = '- [ ] **%s**' % b['title']
            if b.get('milestone'):
                row += ': %s' % b['milestone']
            lines.append(row)
            if b.get('why'):
                lines.append('  - *Why:* %s' % b['why'])
    if pl.get('stop'):
        lines += ['', '## Stopping / Not Doing', '']
        for s in pl['stop']:
            lines.append('- %s' % s)
    if start.get('steps'):
        lines += ['', '## %s' % (start.get('label') or ('First week' if d.get('kind') == 'month' else 'First 30 days')), '']
        for x in start['steps']:
            lines.append('- [ ] **%s:** %s' % (x['when'], x['task']))
    if pl.get('habits'):
        lines += ['', '## Habits', '']
        for h in pl['habits']:
            lines.append('- %s' % h)
    if en.get('gave') or en.get('drained'):
        lines += ['', '## Energy Audit', '']
        if en.get('gave'):
            lines.append('**Gave energy (keep & double down):**')
            for x in en['gave']:
                lines.append('- %s' % x)
            lines.append('')
        if en.get('drained'):
            lines.append('**Drained energy (cut or automate):**')
            for x in en['drained']:
                lines.append('- %s' % x)
    if au:
        lines += ['', '## Hand to AI Next', '']
        for a in au:
            lines.append('- [ ] **%s:** %s *(evidence: %s)*' % (a.get('task', ''), a.get('how', ''), a.get('evidence', '')))
    lines.append('')
    return '\n'.join(lines)


def build(d, out):
    html = open(TEMPLATE, encoding='utf-8').read()
    blob = json.dumps(d, indent=1, ensure_ascii=False).replace('</', '<\\/')
    html = BLOCK.sub(lambda m: m.group(1) + '\n' + blob + '\n' + m.group(3), html, count=1)
    title = 'Example Wrapped' if d.get('source') == 'sample' else "%s's %s Wrapped" % (d.get('name') or 'Your', d.get('label'))
    html = html.replace('<title>Wrapped</title>', '<title>%s</title>' % html_lib.escape(title), 1)
    out_dir = os.path.dirname(os.path.abspath(out))
    os.makedirs(out_dir, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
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
    ap.add_argument('--no-plan', action='store_true', help="don't write the Markdown plan file")
    a = ap.parse_args()
    if a.sample:
        d = template_data()
    elif a.data:
        try:
            d = json.load(open(a.data, encoding='utf-8'))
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
        os.makedirs(os.path.dirname(hist), exist_ok=True)
        with open(hist, 'w', encoding='utf-8') as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
        print('saved', hist)
    build(d, out)
    print('built', out)
    if not a.sample and not a.no_plan:
        plan_md = render_plan_md(d)
        if plan_md:
            out_dir = os.path.dirname(os.path.abspath(out))
            plan_path = os.path.join(out_dir, 'plan-%s.md' % next_slug(d))
            with open(plan_path, 'w', encoding='utf-8') as fh:
                fh.write(plan_md)
            print('plan', plan_path)
    if a.open:
        if sys.platform == 'darwin':
            subprocess.run(['open', out])
        else:
            webbrowser.open('file://' + out)


if __name__ == '__main__':
    main()
