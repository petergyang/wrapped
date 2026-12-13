# Wrapped reference

## Commands

```sh
python3 scripts/sessions.py --detect            # coding-agent logs on this computer, how far back, saved months
python3 scripts/sessions.py --period 2026-12    # a month (month to date if it's this month)
python3 scripts/sessions.py --period 2026 --git # a year (year to date if it's this year), plus your git commits
python3 scripts/build.py data.json --open       # check, save to history, write ~/wrapped/wrapped-<period>.html, open
python3 scripts/build.py data.json --check      # only check
python3 scripts/build.py --sample --open        # the example page
```

Both scripts need only Python 3.9+. Archived Codex sessions (`.jsonl.zst`) need Python 3.14+ or the `zstd` command; without either, they are skipped with a note.

## Files

| Path | What it holds |
|---|---|
| `~/.config/wrapped/config.md` | Settings from onboarding |
| `~/.config/wrapped/history/sessions/<YYYY-MM>.json` | Monthly coding-agent counts, saved by every `sessions.py` run |
| `~/.config/wrapped/history/<YYYY-MM or YYYY>.json` | The data behind each Wrapped, saved by `build.py` |
| `~/wrapped/wrapped-<YYYY-MM or YYYY>.html` | The pages |

Saved session months hold counts, project folder names, skill names and phrases of 6 words or fewer typed 3+ times. They never hold full prompts.

## Settings file

```md
# Wrapped settings

Name: Sam
Scope: work only
Skip folders: family
People: first names

## Sources
- [x] AI chats and memory
- [x] Claude Code
- [x] Codex
- [x] Git commits
- [x] Calendar (Google Calendar)
- [x] Meeting notes (Granola)
- [x] Email I sent (Gmail)
- [ ] Slack (not connected)
- [ ] Mercury (connected, off: not work)
- [x] Custom: ~/Documents/weekly-notes (my Friday notes)
```

`Scope` is `work only` or `work and personal`. `Skip folders` is passed to `sessions.py --skip-projects`. `People` is `first names` or `none`. A source the person turned off stays in the list, unchecked, so you don't ask about it again.

## From sessions.py to cards

| Script output | Card field |
|---|---|
| `totals.prompts_you_typed`, `sessions`, `active_days`, `longest_streak_days` | `numbers.tiles` (pick the 4 strongest; labels like "messages you sent", "days you used AI") |
| `hours_0_to_100`, `peak_hour` | `numbers.hours`, `numbers.peakNote` |
| `skills` | `skills.top` (first 5). If you can see the installed skills, the ones missing from `skills_used` go in `idle` and `idleExamples` |
| `repeated_phrases` | Candidates for `quote` and `signature`. Confirm the context in chats before using one |
| `projects` | Candidates for `moves` and `themes`. Use a plain description ("a word game") instead of a folder name unless the project is public or the person said it's fine |
| `by_month` (year) or `by_day` (month, roll it into weeks) | A `flex` chart |
| `git.by_month`, `git.commits` | A `flex` chart, or a stat for a month |
| `longest_session`, `busiest_day` | A `flex` stat, or evidence for `unnoticed` |
| `models_by_sessions` | How many sessions used each model. A `flex` list if the person cares about models |
| `months_from` | Say which months came from saved summaries if the person asks why a number differs from the logs |

Counts from a month to date cover only the days so far. Say "so far" in lines where it matters.

## What month and year change on the page

Set `kind` and `label`, and the page adjusts its own words: "Peter's December" or "Peter's 2026", "Three moments from your month", "Three things to hand me next month", and "That's your December so far." when `toDate` is true. You never edit the page.
