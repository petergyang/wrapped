---
name: wrapped
description: "Turn your month or year into an evidence-backed visual review and a grounded plan for what comes next, built locally from your AI tools (Claude Code, Codex, Antigravity, Gemini CLI, ChatGPT, Claude), memory files, git, calendar, meeting notes, and email. Use when someone asks for their Wrapped, a year or month in review, an end-of-year plan, or a monthly look back."
---

# Wrapped

Input: a period (month to date, year to date, or a past month or year).
Output: one private interactive page (`~/wrapped/wrapped-<period>.html`) and one editable Markdown plan (`~/wrapped/plan-<next>.md`) that future runs read back to track progress.

Scripts count and build. You read, judge, and write. The page is `assets/template.html`; only fill its `wrap-data` JSON. The writing bar, card fields, and privacy rules live inside that file (`<script id="make-mine-recipe">`). Read that recipe before writing. Commands, local tool paths, and script-to-card mapping live in [reference.md](reference.md).

## 1. Local privacy and period

On a first run, open with one clear reassurance: this skill runs locally on your computer, read-only, with no cloud database, no account, and no data sharing unless you choose to export a card.

If the request already names a period ("month", "year", "november", "2026"), use it. Otherwise ask and wait:

1. **Month to date** (this month so far + next month plan)
2. **Year to date** (this year so far + next year plan)

A past month or year works too. On a first run, ask this together with onboarding below.

## 2. Onboarding (first run or `/wrapped settings`)

Run this when `~/.config/wrapped/config.md` does not exist, or when the user asks to change settings.

1. Run `python3 scripts/sessions.py --detect` to find which local AI tools are installed (**Claude Code, Codex/ChatGPT, Antigravity, Gemini CLI**), their local **session logs** and **memory files**, desktop apps, saved monthly summaries, and existing plan files. Check your own connected tools too: chat history or memory, calendar, email, meeting notes, Slack or Teams, task trackers, and docs.
2. Show one table: **Source | Found | Goes back to | Included**. List both session logs and memory files for each detected local tool. For connectors write "connected". Include every work source you found by default, mark obvious non-work connectors (such as banking) off, and mark unreachable web/desktop chat apps clearly with a short note on how to include them (run there or paste an export).
3. Ask everything in one numbered message:
   1. Month to date or year to date (if not already named)?
   2. Turn any source or memory folder off, or add a folder or doc (such as notes, journal, or a goal doc)?
   3. What first name should the cards use?
   4. Scope: **Work only** (default) or **Work and personal life**? In work-only mode, list any detected project folders that look personal (such as `family`) and ask which to skip.
   5. People's names on cards: first names (default) or none?
   6. Home time zone: is `computer_timezone` from `--detect` where they normally live and work? If they are traveling, use their home zone, or peak hours and busiest days will be wrong.
4. If Claude Code or Gemini CLI keeps only 30 days of logs and does not reach the start of the period, say which months will be missing. For Claude Code (`keeps_a_year: false`), offer to set `"cleanupPeriodDays": 400` in `~/.claude/settings.json`, changing it only on a yes. Note that `/wrapped` saves a monthly summary on every run so monthly runs keep the full year even without changing retention.
5. Save answers to `~/.config/wrapped/config.md` in the format in [reference.md](reference.md) and show the file path.

## 3. Gather evidence

- **Counts come only from scripts.** Run `python3 scripts/sessions.py --period <YYYY-MM|YYYY>`, adding `--git` when git is enabled and `--skip-projects <folders>` for skipped folders. Never estimate a count by eye.
- **Read local memory files** that onboarding enabled (`MEMORY.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Codex `memories/`, Antigravity `knowledge/`) to pick up recurring goals, preferences, and context.
- **Check for a previous plan.** If `~/wrapped/plan-<period>.md` (or `~/wrapped/plan-<YYYY>.md` during a monthly review) exists, read it so you can grade real progress against what the user planned (`prevPlan`).
- **For a year, start from saved months.** Read `~/.config/wrapped/history/<YYYY-MM>.json` for months already wrapped, reuse their verified facts, and gather only the gaps. If you can run subagents, split the gaps by quarter and return dated facts rather than prose.
- **Read connectors from `config.md` read-only.** Never send, post, accept, or modify anything. Scan titles and snippets first; open full items only to verify something you will write.
- If a source is empty or fails, note it in one line and continue.

## 4. Proactive mirror and confirm

Before generating the final HTML and plan, present a concise, evidence-backed summary in chat and propose a draft plan for the user to confirm. Never hand them blank journaling questions.

Show:

1. **What your conversations and tools showed:** key counted numbers, top 3 themes or wins, one candid blind spot, and progress against any prior plan.
2. **Suggested Energy Audit:** 2 to 3 things that seemed to give energy vs. 2 to 3 that created friction or drained time, each tied to evidence.
3. **Suggested Plan for next year or next month:**
   - **Theme** (short, plain phrase)
   - **Top 3 Big Bets** (each with a concrete Q1 or next-month milestone)
   - **Stopping / Not Doing** (2 to 3 recurring loops or commitments to cut)
   - **3 things to hand to AI** (repeated tasks spotted in logs)

Ask in one line: *"Tell me what to swap, cut, or add, or say **looks good** and I'll build your page and Markdown plan."*

Skip this pause only if the user explicitly asked for a quick or zero-question run.

## 5. Write data, build, and check

1. Write the JSON described in `<script id="make-mine-recipe">` to a scratch file outside any project repo. Set `source` to `"personal"` and `scope` to `"work only"` or `"work and personal"`. Map script counts as shown in [reference.md](reference.md). In `work and personal` mode, set `"private": true` on cards with personal details (health, family, personal money) so the Share button warns before posting.
2. Run `python3 scripts/build.py <data.json> --open`. It checks the JSON, saves history to `~/.config/wrapped/history/`, writes `~/wrapped/wrapped-<period>.html`, writes `~/wrapped/plan-<next>.md`, and opens the page. Fix errors in the data, never in the template.
3. Run every check in [eval.md](eval.md) and fix any failure before presenting the result.
4. In chat, list every person's name used and show the `unnoticed` card and `letter`. Ask what to cut or change before anything is shared, apply edits, and rebuild if needed.

## 6. Hand it over

Share both file paths: `~/wrapped/wrapped-<period>.html` and `~/wrapped/plan-<next>.md`. Remind the user that everything stayed local, each card has **Share this card** for a 1080x1350 PNG, and **1-page plan** prints or copies the plan as Markdown (and `plan-<next>.md` can be edited directly or opened with `/human-review`).

After a monthly run, offer once to schedule `/wrapped` on the 1st of each month for the month that just ended, setting it up only on a yes.
