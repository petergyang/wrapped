# Wrapped reference

## Commands

```sh
python3 scripts/sessions.py --detect            # local AI tools, logs, memory files, saved months, saved plans
python3 scripts/sessions.py --period 2026-12    # one month (month to date if current month)
python3 scripts/sessions.py --period 2026 --git # one year (year to date if current year) + git commits
python3 scripts/sessions.py --period 2026 --count "too long|shorter"  # count messages that contain these words
python3 scripts/sessions.py --period 2026 --messages msgs.txt  # also write their messages to a file to read and search
python3 scripts/sessions.py --period 2026 --skip-projects taxes --skip-tools codex  # leave more out for this run
python3 scripts/build.py data.json --open       # check, save history, build the page, open
python3 scripts/build.py data.json --check      # validate JSON only
python3 scripts/build.py --sample --open        # build and open the Sam example page
```

Both scripts require Python 3.9+ and zero third-party packages. Codex can compress chats in place or in the archive. Reading `.jsonl.zst` files requires Python 3.14+ or `zstd`. Without either, the counter skips them with a warning.

## Detected local AI tools and memory paths

| Tool | Local session logs | Local memory and instructions |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl`, `~/.claude/history.jsonl` | `~/.claude/projects/*/memory/*.md`, `~/.claude/CLAUDE.md` |
| Codex / ChatGPT | `.jsonl` and `.jsonl.zst` under `~/.codex/sessions/` and `~/.codex/archived_sessions/`, then `~/.codex/history.jsonl` | `~/.codex/memories/**/*.md`, `~/.codex/memories_v2/*.md`, `~/.codex/AGENTS.md` |
| Antigravity (app, IDE, CLI) | `~/.gemini/antigravity{,-ide,-cli}/brain/*/.system_generated/logs/transcript.jsonl` | `~/.gemini/antigravity{,-ide,-cli}/knowledge/**/*.md`, `~/.gemini/GEMINI.md` |
| Gemini CLI | `~/.gemini/tmp/*/chats/*.json` and `*.jsonl`, `~/.gemini/tmp/*/logs.json` | `~/.gemini/GEMINI.md` |

`history.jsonl` and `logs.json` hold what the user typed in the terminal. `sessions.py` uses them only for chats whose full log is gone, and `sources.claude_code.from_history` says how many messages came from there. Those chats have no models or replies.

## Files

| Path | What it holds |
|---|---|
| `~/.config/wrapped/config.md` | Saved settings |
| `~/.config/wrapped/history/sessions/<YYYY-MM>.json` | Monthly AI session counts, saved by every `sessions.py` run |
| `~/.config/wrapped/history/<YYYY-MM or YYYY>.json` | Full Wrapped data behind each run, including its plan, saved by `build.py` |
| `~/wrapped/wrapped-<YYYY-MM or YYYY>.html` | Private Wrapped pages, each ending with its plan |

Saved session months hold counts, folder names, skill names, model names, and random session IDs, never anything the user typed. For a skipped folder they leave out the skill and model names. Only the user's own account on the computer can open these files.

A folder inside a git repo counts under the repo, and a git worktree counts under its main copy.

## Settings file

```md
# Wrapped settings

Name: Sam
Scope: work and personal
Skip folders: none
People: first names
Time zone: America/Los_Angeles

## Sources
- [x] Claude Code logs (~/.claude/projects)
- [x] Claude Code memory (~/.claude/projects/*/memory, ~/.claude/CLAUDE.md)
- [x] Codex logs (~/.codex/sessions)
- [x] Codex memory (~/.codex/memories)
- [x] Antigravity logs (~/.gemini/antigravity, antigravity-ide, antigravity-cli)
- [x] Gemini CLI logs (~/.gemini/tmp)
- [x] Git commits
- [x] Calendar (Google Calendar)
- [x] Meeting notes (Granola)
- [x] Email I sent (Gmail)
- [ ] Slack (not connected)
- [ ] Mercury (connected, off: banking)
- [x] Custom: ~/Documents/weekly-notes (my Friday notes)
```

`Scope` is `work and personal` (default) or `work only`. `Skip folders` lists only folders the user asked to leave out, as names (`taxes`) or paths (`~/work/client`), separated by commas. `sessions.py` leaves out each one with everything inside it, and any AI tool whose logs line is unchecked. Keep those lines worded as above so it can read them. `People` is `first names` or `none`. `Time zone` is the user's home zone; `sessions.py` reads it from this file and counts every day and hour in it. Sources the user turned off stay unchecked so later runs leave them out.

## Counting phrases

`--count` finds whole words in any letter case; `|` means or, and you can repeat the flag. Use `messages` on cards. `whole_message` is how often the phrase was the entire message. Messages over 100 words are left out because they are mostly pasted text, and `left_out_long_messages` says roughly how many matched. Add `--from <file>` to count in the file `--messages` wrote, which takes a second instead of rereading every log. Read the `examples` before you write a claim: a word can match for the wrong reason.

## From `sessions.py` to cards

| Script output | Card field |
|---|---|
| `totals.prompts_you_typed`, `sessions`, `active_days`, `longest_streak_days` | `numbers.tiles` (pick the 4 strongest) |
| `totals.by_agent` | Breakdown across Claude Code, Codex, Antigravity, Gemini CLI (optional `flex` list) |
| `hours_0_to_100`, `peak_hour` | `numbers.hours`, `numbers.peakNote` |
| `projects_skipped`, `tools_off` | Check these match what the user turned off |
| `logs_start` (tools whose logs begin over a week into the period) | `numbers.footnote` |
| `--themes` shares | `themes` |
| `skills` | `skills.top` (first 5) |
| `repeated_phrases` (only from chats still on this computer) | Candidates for `quote` and `signature` (confirm the count with `--count`) |
| `projects` | Candidates for `moves` (use plain descriptions for private folders); an early `last` date is a candidate for `unfinished` |
| `by_month` (year) or `by_day` (month, roll into weeks) | `flex` chart |
| `git.commits`, `git.repos`, `git.top_repos`, `git.by_month` (year) or `git.by_week_starting` (month) | `code` |
| `weekdays_mon_first` | `flex` chart of messages by day of the week |
| `longest_session`, `busiest_day` | `flex` stat, or evidence for `unnoticed` |
| `models_by_sessions` | Optional `flex` list if the user cares about models |
| `months_from` | Explains which months came from saved summaries after logs expired |

## The deck

A cover plus at most 15 cards. `flex` shows only when `skills` is empty. The page ends with four plan cards:

1. **Goal:** `plan.goal`, `plan.loves`, `energy.gave`, `energy.drained`
2. **Three suggested bets:** `plan.theme`, `plan.line`, `plan.bets`
3. **What to stop, and what to hand to AI:** `plan.stop`, `automate`
4. **First 30 days** (or first week, for a month): `plan.start.steps`, `plan.habits`

`build.py` saves the plan with the rest of the page's data, and `sessions.py --detect` lists it under `saved_plans` on the next run.

## What month and year change on the page

Set `kind` (`"month"` or `"year"`), `label`, `year`, `toDate`, and `plan.nextLabel`, and `template.html` adjusts all headings and chapter walls automatically. Never edit the template's code to fit a run.
