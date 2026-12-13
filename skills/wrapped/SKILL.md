---
name: wrapped
description: Turn your month or year of work into a Wrapped-style story you tap through, built from your AI chats, coding-agent sessions, git, calendar, meeting notes, email and other tools you connect. Use when someone asks for their Wrapped, a year or month in review, a recap of what they did with AI, or a monthly look back.
---

# Wrapped

Input: a period (month to date, year to date, or a past month or year). Output: one private page, `~/wrapped/wrapped-<period>.html`, with full-screen cards the person taps through and shares one at a time.

Scripts do the counting and the building. You do the reading, the judgment and the writing. The page is `assets/template.html`; you only ever fill its data. The writing bar, every field and the privacy rules live in the recipe inside that file (`<script id="make-mine-recipe">`). Read it before you write anything. Commands, the settings file and how to map counts to cards are in [reference.md](reference.md).

## 1. Pick the period

If the request already names one ("month", "year", "november", "2026"), use it. Otherwise ask, and wait:

1. **Month to date** (this month so far)
2. **Year to date** (this year so far)

A past month or year works too. On a first run, ask this together with the onboarding questions below.

## 2. Onboarding (first run only)

Run this when `~/.config/wrapped/config.md` doesn't exist, or when the person asks to change their settings.

1. Run `scripts/sessions.py --detect` to see which coding agents have logs and how far back they go. Then check your own tools: chat history or memory, calendar, email, meeting notes, Slack or Teams, task trackers, docs. If you can't read past chats (a coding agent usually can't reach claude.ai or ChatGPT history), list them as not reachable from here; the session logs stand in.
2. Show one table: **Source | Found | Goes back to | Included**. Fill "Goes back to" for log sources from `--detect`; for connectors write "connected". Include every work source you found by default, and list obvious non-work ones (banking, for example) as off. Mark anything you can't reach as "not connected" and say in a few words how to connect it.
3. Ask everything in one numbered message:
   1. Month to date or year to date?
   2. Turn any source off, or add one? Anything you can read counts: a notes folder, a journal doc, a Sheet.
   3. What first name should the cards use?
   4. Work only (default), or work and personal life? In work only, also list the project folders from the logs that look personal (like `family`) and ask which to leave out.
   5. People's names on the cards: first names (default) or none?
4. If Claude Code keeps logs for only 30 days (`keeps_a_year: false`) and its logs don't reach back to the start of the period, say that those months will be missing. Offer to set `"cleanupPeriodDays": 400` in `~/.claude/settings.json`, and change it only on a yes. Mention that `/wrapped` saves a summary of each month it reads, so monthly runs keep the year even without the change.
5. Save the answers to `~/.config/wrapped/config.md` in the format in [reference.md](reference.md). Show the file path. Later, "stop reading Slack" or `/wrapped settings` edits it.

## 3. Gather

- **Counts come only from scripts.** Run `scripts/sessions.py --period <YYYY-MM|YYYY>`, adding `--git` when git is a source and `--skip-projects <folders>` for the folders the settings leave out. Never estimate a count by reading logs yourself. Each run also saves that month's summary, so a later year review still has it after the logs are deleted.
- **For a year, start from saved months.** Read `~/.config/wrapped/history/<YYYY-MM>.json` for any month already wrapped. Reuse its moves, quotes and people, and gather only the gaps. If you can run subagents, give each one a quarter of the gaps to read and have it return facts with dates, not prose.
- **Read connectors from the settings file,** read-only. Never send, post, accept or change anything. Follow the recipe's budget: titles and snippets first, and open a full item only to confirm something you will write.
- If a source is empty or fails, say so in one line and keep going.

## 4. Write the data

Write the JSON the recipe describes to a scratch file, not inside a project folder. Set `source` to `"personal"`, and set `kind`, `label`, `year`, `toDate` and `period`. Map the script's numbers to cards as [reference.md](reference.md) shows. For a month's "shift" card, compare against last month's saved file when there is one.

Hold every line to the recipe's bar. Each card needs a count or two or three concrete examples, and a line that would fit anyone gets rewritten or cut. Apply the settings: no personal topics in work-only mode, and no names when names are off.

## 5. Build and check

1. Run `scripts/build.py <data.json> --open`. It checks the data, saves it to `~/.config/wrapped/history/`, writes the page and opens it. Fix errors in the data, never in the template.
2. Check the data against [eval.md](eval.md) and fix anything that fails.
3. In the chat, list every person's name you used and show the "unnoticed" card and the letter. Ask what to cut or change, apply the answer, and rebuild.

## 6. Hand it over

Give the page path. Each card has **Share this card**, which makes an image to post, and nothing leaves the computer unless the person shares it. If you can publish pages (for example, Claude artifacts), offer to publish a private copy they can open on their phone. Publish only on a yes.

After a month-to-date or month run, offer once to run `/wrapped` automatically on the 1st of each month for the month that just ended, using your scheduler if you have one. Set it up only on a yes.
