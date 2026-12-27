# Wrapped

Turn your month or year into an evidence-backed visual review and a grounded plan for what comes next, built locally from your AI tools, memory files, calendar, meetings, and git.

![Tapping through a December Wrapped](assets/wrapped-demo.gif)

## Problem

Most AI recaps only count tokens and streaks. They miss what you actually shipped, who you worked with, and the patterns you did not notice. And most New Year plans start from a blank page of wishful resolutions disconnected from how you actually spent your time.

Coding agents also delete old sessions (Claude Code and Gemini CLI clear logs after 30 days by default), so by December most of your year is gone.

## What /wrapped does

`/wrapped` reads your month or year across your local AI tools and connected apps, then turns it into full-screen paper cards you tap through plus an editable 1-page Markdown plan:

- **The numbers:** messages, active days, streaks, and peak hours counted deterministically by a local script across Claude Code, Codex, Antigravity, and Gemini CLI.
- **About you:** a real quote, your go-to move, the opinion you kept defending, and a suggested job title.
- **Your work & people:** your biggest moments, top skills, tool charts (git, calendar, email, Slack), and the people you worked with most.
- **Looking back:** how your last plan held up, a candid blind spot you might have missed, and how the way you work shifted.
- **Your plan for next year or next month:** a proactive, evidence-backed **Energy Audit** (what gave vs. drained energy), **Top 3 Big Bets** with concrete milestones, **Stopping / Not Doing** list, **3 things to hand to AI**, and a closing letter.
- **Editable Markdown plan:** automatically saved to `~/wrapped/plan-<next>.md` (and viewable/printable inside the page) so next month's `/wrapped` checks real progress against what you planned.

Every card needs real evidence. If a line would fit anyone, the skill rewrites it or cuts it.

Run it monthly and it saves a lightweight summary each time, so your year review stays complete even after your agents expire old logs.

## How to install /wrapped

### Claude Code, Codex, Antigravity, Cursor, or Gemini CLI

Paste this into your agent:

```text
Install the /wrapped skill globally from https://github.com/petergyang/wrapped
```

Or install it with `npx`:

```sh
npx skills add petergyang/wrapped --skill wrapped --global --yes
```

Needs Python 3.9+ and zero third-party packages.

### ChatGPT, Claude.ai, or Gemini web (no install needed)

Turn on memory or chat search, open a new chat, and paste:

```text
Make my Wrapped (evidence-backed review + next-period plan) using the /wrapped skill at https://github.com/petergyang/wrapped
1. Reassure me this stays private. Ask me: month or year (or a past period)?
2. Review my available chats, memory, and connected tools (calendar, email, meeting notes, docs).
3. Before building the final page, show what you found across my conversations and propose a draft Energy Audit, Stopping list, and Top 3 Bets for next year/month so I can confirm or tweak them.
4. Build my visual Wrapped page using skills/wrapped/assets/template.html (change only the JSON data block) plus a 1-page Markdown plan.
```

## How to use /wrapped

```text
/wrapped
```

Or name a period directly:

```text
/wrapped 2026
/wrapped november
```

On your first run, `/wrapped` automatically checks which local AI tools and memory files are on your computer (Claude Code, Codex/ChatGPT, Antigravity, Gemini CLI) plus any connected tools, shows one table of what it found, and lets you pick what to include.

Before generating the final page, it shows what your conversations revealed and **proactively suggests** your Energy Audit, Stopping list, and Top 3 Bets so you just confirm or tweak instead of filling out a blank questionnaire.

When it finishes, your page opens in your browser and your editable plan is saved to `~/wrapped/plan-<next>.md` (ready to edit directly or review visually with [`/human-review`](https://github.com/petergyang/human-review)).

![Cards from a real December Wrapped: the numbers, a suggested job title, and something you might not have noticed](assets/wrapped-cards.png)

Before you share anything, `/wrapped` lists every person's name used and shows your candid blind spot and closing letter in chat so you can cut anything you want. **Share this card** exports any card as a 1080x1350 PNG, and warns if a card is marked private.

## Privacy

Everything runs locally on your computer. There is no cloud database, no account, and no data sharing unless you explicitly export or post a card. Your agent logs and connectors are read-only. Monthly summaries save only counts, folder names, skill names, model names, and short phrases repeated 3+ times, never full prompts. Unofficial, and not affiliated with Spotify.

## What's inside

- [`SKILL.md`](skills/wrapped/SKILL.md) contains local-first onboarding, the proactive check-in, and the workflow.
- [`reference.md`](skills/wrapped/reference.md) contains commands, detected tool/memory paths, settings, and card mappings.
- [`eval.md`](skills/wrapped/eval.md) contains the pass/fail checks run before showing your page.
- [`template.html`](skills/wrapped/assets/template.html) is the visual page, 1-page plan view, and embedded web-chat recipe.
- [`sessions.py`](skills/wrapped/scripts/sessions.py) detects installed AI tools and memory files, counts sessions, and caches monthly summaries.
- [`build.py`](skills/wrapped/scripts/build.py) validates your data, builds the HTML page, and exports `~/wrapped/plan-<next>.md`.
- [`.codex-plugin/plugin.json`](.codex-plugin/plugin.json) and [`build_plugin.py`](scripts/build_plugin.py) package the ChatGPT/Codex plugin.

## Want more great AI skills?

Check out [Behind the Craft](https://behindthecraft.com), my personal AI system with over a dozen other quality skills (like [`/human-review`](https://github.com/petergyang/human-review) and [`/no-ai-slop`](https://github.com/petergyang/no-ai-slop)) and courses.

Subscribe to my [YouTube channel](https://www.youtube.com/@PeterYangYT?sub_confirmation=1) and [newsletter](https://creatoreconomy.so) for practical AI tutorials and interviews.

## License

MIT
