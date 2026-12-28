# Wrapped reference

## Commands

```sh
python3 scripts/sessions.py --detect            # local AI tools, logs, memory files, saved months, prior plans
python3 scripts/sessions.py --period 2026-12    # one month (month to date if current month)
python3 scripts/sessions.py --period 2026 --git # one year (year to date if current year) + git commits
python3 scripts/build.py data.json --open       # check, save history, build HTML + Markdown plan, open
python3 scripts/build.py data.json --check      # validate JSON only
python3 scripts/build.py --sample --open        # build and open the Sam example page
```

Both scripts require Python 3.9+ and zero third-party packages. Archived Codex sessions (`.jsonl.zst`) need Python 3.14+ or `zstd`; without either, they are skipped with a note.

## Detected local AI tools and memory paths

| Tool | Local session logs | Local memory and instructions |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | `~/.claude/projects/*/memory/*.md`, `~/.claude/CLAUDE.md` |
| Codex / ChatGPT | `~/.codex/sessions/**/*.jsonl`, `~/.codex/archived_sessions/*.jsonl*` | `~/.codex/memories/**/*.md`, `~/.codex/memories_v2/*.md`, `~/.codex/AGENTS.md` |
| Antigravity | `~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl` | `~/.gemini/antigravity/knowledge/**/*.md`, `~/.gemini/GEMINI.md` |
| Gemini CLI | `~/.gemini/tmp/*/chats/*.json`, `~/.gemini/tmp/*/logs.json` | `~/.gemini/GEMINI.md` |

Desktop apps without plain-text local logs (ChatGPT Desktop, Claude Desktop, Cursor) are noted by `--detect` so onboarding can explain how to include them via web chat or pasted exports.

## Files

| Path | What it holds |
|---|---|
| `~/.config/wrapped/config.md` | Saved onboarding settings |
| `~/.config/wrapped/history/sessions/<YYYY-MM>.json` | Monthly AI session counts, saved by every `sessions.py` run |
| `~/.config/wrapped/history/<YYYY-MM or YYYY>.json` | Full Wrapped data behind each run, saved by `build.py` |
| `~/wrapped/wrapped-<YYYY-MM or YYYY>.html` | Private visual Wrapped + Plan pages |
| `~/wrapped/plan-<YYYY or YYYY-MM>.md` | Editable Markdown plan for the next year or month |

Saved session months hold counts, project folder names, skill names, model names, and short phrases (2 to 6 words) typed 3+ times. They never store full prompts.

## Settings file

```md
# Wrapped settings

Name: Sam
Scope: work only
Skip folders: family
People: first names
Time zone: America/Los_Angeles

## Sources
- [x] Claude Code logs (~/.claude/projects)
- [x] Claude Code memory (~/.claude/projects/*/memory)
- [x] Codex logs (~/.codex/sessions)
- [x] Codex memory (~/.codex/memories)
- [x] Antigravity logs (~/.gemini/antigravity/brain)
- [x] Gemini CLI logs (~/.gemini/tmp)
- [x] Git commits
- [x] Calendar (Google Calendar)
- [x] Meeting notes (Granola)
- [x] Email I sent (Gmail)
- [ ] Slack (not connected)
- [ ] Mercury (connected, off: not work)
- [x] Custom: ~/Documents/weekly-notes (my Friday notes)
```

`Scope` is `work only` or `work and personal`. `Skip folders` maps to `sessions.py --skip-projects`. `People` is `first names` or `none`. `Time zone` is the user's home zone; `sessions.py` reads it from this file and counts every day and hour in it. Sources the user turned off stay unchecked so onboarding does not ask again.

## From `sessions.py` to cards

| Script output | Card field |
|---|---|
| `totals.prompts_you_typed`, `sessions`, `active_days`, `longest_streak_days` | `numbers.tiles` (pick the 4 strongest) |
| `totals.by_agent` | Breakdown across Claude Code, Codex, Antigravity, Gemini CLI (optional `flex` list) |
| `hours_0_to_100`, `peak_hour` | `numbers.hours`, `numbers.peakNote` |
| `skills` | `skills.top` (first 5); unused installed skills go in `skills.idle` and `skills.idleExamples` |
| `repeated_phrases` | Candidates for `quote` and `signature` (confirm context before using) |
| `projects` | Candidates for `moves` and `themes` (use plain descriptions for private folders) |
| `by_month` (year) or `by_day` (month, roll into weeks) | `flex` chart |
| `git.by_month`, `git.commits`, `git.top_repos` | `flex` chart or list |
| `longest_session`, `busiest_day` | `flex` stat or evidence for `unnoticed` |
| `models_by_sessions` | Optional `flex` list if the user cares about models |
| `months_from` | Explains which months came from saved summaries after logs expired |

For `shift.beforeStat` and `shift.afterStat`, always pass `{"value": "...", "label": "..."}`.

## Plan fields and compounding loop

- `prevPlan`: populate when `~/wrapped/plan-<period>.md` (or the active annual plan) exists. Grade each item `done`, `progress`, or `dropped` using real evidence.
- `energy`: populate `gave` and `drained` (up to 4 items each) from evidence confirmed in the proactive check-in.
- `plan`: populate `nextLabel` (`"2027"` or `"January 2027"`), `theme`, `line`, `bets` (up to 4, each with `title`, `milestone`, `why`), `stop` (up to 4 anti-goals or commitments to drop), and `habits` (up to 3 weekly rhythms).
- `futureLetter`: optional closing note dated the end of the next period (`"December 31, 2027"`).

When `build.py` runs, it writes both `~/wrapped/wrapped-<period>.html` and `~/wrapped/plan-<next>.md`. Future runs detect `~/wrapped/plan-*.md` automatically via `sessions.py --detect`.

## What month and year change on the page

Set `kind` (`"month"` or `"year"`), `label`, `year`, `toDate`, and `plan.nextLabel`, and `template.html` adjusts all headings and chapter walls automatically. Never edit the template's code to fit a run.
