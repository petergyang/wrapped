---
name: wrapped
description: "Turn your month or year into an evidence-backed visual review and a plan for what comes next, built from your AI tools (Claude Code, Codex, Antigravity, Gemini CLI, ChatGPT, Claude), memory files, git, calendar, meeting notes, and email. Use when someone asks for their Wrapped, a year or month in review, an end-of-year plan, or a monthly look back."
---

# Wrapped

Input: a period (month to date, year to date, or a past month or year).
Output: one private interactive page (`~/wrapped/wrapped-<period>.html`) and one editable Markdown plan (`~/wrapped/plan-<next>.md`) that future runs read back to track progress.

Scripts count and build. You read, judge, and write. The page is `assets/template.html`; only fill its `wrap-data` JSON. The writing bar, card fields, and privacy rules live inside that file (`<script id="make-mine-recipe">`). Read that recipe before writing. Commands, file paths, and script-to-card mapping live in [reference.md](reference.md). Run every command from this skill's folder.

The whole run is: welcome, one reply from the user, then the finished page. Never stop in between to show a text draft.

## 1. Pick the period

Use the period the user named ("month", "november", "2026"). Otherwise don't ask:

- **December:** this year so far, with a plan for next year.
- **January:** last year, with a plan for this year.
- **First week of any other month:** the month that just ended.
- **Any other day:** this month so far, with a plan for next month.

## 2. Welcome (first run or `/wrapped settings`)

Run this when `~/.config/wrapped/config.md` does not exist, or when the user asks to change settings.

1. Run `python3 scripts/sessions.py --detect`, and check which of your own connected tools hold work (calendar, email, meeting notes, chat, task trackers, docs).
2. Settle the settings yourself, using these defaults:
   - **Sources:** every work source you found. Leave out banking, health, and other personal apps.
   - **Name:** their first name from the account, git, or memory files.
   - **Scope:** work only. Skip project folders that look personal, such as `family`.
   - **People:** first names.
   - **Time zone:** the zone they live in. If the computer disagrees with their calendar or memory files, they are probably traveling, so use the home zone. If you still can't tell, ask in question 3.
3. Send one short, warm message like this, then wait for the reply. Name the real tools you found (up to three AI tools and three apps). No table, session counts, file paths, or settings list. With no connected apps, leave that part out and suggest a calendar or email in question 3.

   > **Hey Sam, welcome to your Wrapped!**
   >
   > I'll look back at your 2026 and help you plan 2027. I'll read your chats in Claude Code and Codex, plus the apps you've connected, like Google Calendar, Granola, and Gmail. Then I'll turn it all into a page you can click through.
   >
   > This is your year in review, but I can do a month in review too. Just say `/wrapped november`.
   >
   > It's private: Wrapped has no server or account, and your page stays on your computer. I'll stick to work and skip folders that look personal, like `family`. This is your skill, so change anything you like.
   >
   > Before I start:
   > 1. What's your big goal for 2027?
   > 2. What gives you energy, and what do you love doing?
   > 3. Anything else I should connect, or leave out?

   Swap the year and month wording to fit the period. Mention skipped folders only if you skipped some. If a chat app they use can't be read from here (ChatGPT, Claude, or Cursor desktop), add half a line to question 3 offering to read an export.

   If your sources cover much less than the period (for example, Claude Code only has the last 30 days and nothing else is connected), say how far back you can see and that a calendar or email would fill the gap.

   Never say that everything runs locally or that nothing is sent to a server. You, the AI, process what you read under the same terms as any other chat.
4. When they reply, save `~/.config/wrapped/config.md` in the format in [reference.md](reference.md). Say it takes about 10 minutes and that you'll open the page when it's ready. If they skip a question, carry on without asking again.

**Later runs** skip the welcome. If no saved plan covers the next period or its year, ask questions 1 and 2 in one line. Otherwise use the goal in that plan and start right away.

## 3. Gather evidence

- **Counts come only from scripts.** Run `python3 scripts/sessions.py --period <YYYY-MM|YYYY>`, adding `--git` unless git is turned off in the config, and `--skip-projects <a,b>` for skipped folders. To count how often they said something, use `--count "too long|shorter"` with the same period and skipped folders. Never write your own counting code or estimate by eye.
- **To read their messages,** add `--messages <scratch file>`, then read and search that file. It already leaves out skipped folders. Don't open the raw logs yourself.
- **Read local memory files** that are turned on (`MEMORY.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Codex `memories/`, Antigravity `knowledge/`) for goals, preferences, and context.
- **Find what didn't get finished** (`unfinished`). If `~/wrapped/plan-<period>.md`, `~/wrapped/plan-<YYYY>.md` during a monthly review, or a goals doc exists, grade every goal in it. Otherwise look for projects with real effort and a `last` date well before the period ended, then confirm they didn't ship or move somewhere else.
- **For a year, start from saved months.** Read `~/.config/wrapped/history/<YYYY-MM>.json` for months already wrapped and gather only the gaps.
- **Read connectors read-only.** Never send, post, accept, or modify anything. Scan titles and snippets in small pages; open full items only to verify something you will write. Large results can fill your context, so save them to a scratch file and search that.
- If a source is empty or fails, note it and continue.

## 4. Build the page

1. Write the JSON described in the recipe to a scratch file outside any project repo. Set `source` to `"personal"` and `scope` to `"work only"` or `"work and personal"`. In `work and personal` mode, set `"private": true` on cards with personal details so the Share button warns before posting.
2. **Start the plan from their answers.** Put their goal in `plan.goal` with `source: "you"`, and what they love in `plan.loves`. Every bet should move that goal and lean on what gives them energy. If they skipped the goal, infer one and set `source: "guess"`, which labels it on the page.
3. Run `python3 scripts/build.py <data.json>`. It checks the JSON, saves history, and writes the page and the plan. Fix errors and warnings in the data, never in the template.
4. Run every check in [eval.md](eval.md). Fix any failure and rebuild. To look at one card, open the page with `#card=3&flat` at the end of its address (0 is the cover).
5. Open the page for them: run the same command with `--open`, or use your own browser or file viewer if the user can see it.

## 5. Hand it over

Keep the message short, and don't repeat the cards in chat:

1. One line saying the page is open (or ready, if you couldn't open it), with its link, and that the plan is the last four screens.
2. **Check before sharing:** the people named, and any card that mentions money, clients, or private plans. Skip this if there is nothing.
3. One line: they can ask you to change anything, and **Share this card** saves a card as an image.
4. End with one question, only if it applies:
   - **Claude Code keeps logs for less than a year** (`keeps_a_year: false`): explain that it deletes old chats, so next year's Wrapped would miss them, and ask whether to keep them for 400 days. Only on a yes, set `"cleanupPeriodDays": 400` in `~/.claude/settings.json`. Never fold this into another question.
   - **Otherwise, after a monthly run:** offer once to run `/wrapped` on the 1st of each month. Set it up only on a yes.

Delete scratch files that hold their messages when you're done.
