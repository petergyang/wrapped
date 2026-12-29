# Wrapped

Turn your month or year into a visual review and a plan for what comes next, built from your AI chats, calendar, meetings, email, and git.

![Tapping through an example 2026 Wrapped, from the numbers to the 2027 plan](assets/wrapped-demo.gif)

## Problem

Most AI recaps only count tokens and streaks. They miss what you actually shipped, who you worked with, and the patterns you did not notice. And most New Year plans start from a blank page of wishful resolutions disconnected from how you actually spent your time.

Coding agents also delete old sessions (Claude Code and Gemini CLI clear logs after 30 days by default), so by December most of your year is gone.

## What /wrapped does

`/wrapped` reads your month or year across your local AI tools and connected apps, then turns it into about 15 full-screen paper cards you tap through, ending with a plan:

- **The numbers:** messages, active days, streaks, and peak hours counted by a script on your computer across Claude Code, Codex, Antigravity, and Gemini CLI.
- **What you built:** your commits by month and your top projects.
- **Your work:** your biggest moments, your most-used skills, and what your chats were about.
- **About you:** a real quote, your go-to move, and a suggested job title.
- **Your people:** who you worked with most, and a few thank-yous.
- **The honest part:** what you didn't finish, and a blind spot you might have missed.
- **Your plan for next year or next month:** the last four cards start from your goal and what gives you energy, then cover three suggested bets, what to stop, what to hand to AI, and your first 30 days. The next `/wrapped` checks your progress against it.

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
Make my Wrapped using the /wrapped skill at https://github.com/petergyang/wrapped
1. Welcome me in two or three friendly lines, then ask me three things in one message: my goal for the next year or month, what gives me energy and takes energy away, and anything else you should know about. Wait for my answer.
2. Read my chats, memory, and connected tools (calendar, email, meeting notes, docs).
3. Build the whole page in one go using skills/wrapped/assets/template.html (change only the JSON data block). Don't stop to show me a text draft first.
4. Show me the page.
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

With no period, it does your year in December and January, and your month the rest of the time.

On your first run, it says hello, tells you which chats and apps it will read, and asks three questions:

1. What's your goal for next year?
2. What gives you energy and takes energy away?
3. Anything else I should know about?

Then it takes a few minutes to build the whole page and open it. Ask for any change you want after you've seen it.

It reads all your project folders. To leave something out, say so in question 3 or run `/wrapped settings`.

![Four cards from my own 2026 Wrapped: the numbers, what I built, a suggested job title, and four moments](assets/wrapped-cards.png)

**Share this card** turns any card into a 1080x1350 image, and warns you if a card is marked private.

## Privacy

Wrapped has no server, account, or tracking. The scripts run on your computer, and your page is saved there. Only you can see it unless you share it.

The AI you run it with, such as Claude or Codex, does process what it reads, like in any other chat. Its privacy terms apply. The page also loads its fonts from Google Fonts.

`/wrapped` only reads your logs and connected apps; it never changes them. Monthly summaries save counts, folder names, skill names, model names, and short phrases (2 to 6 words) you typed 3+ times, never longer messages. While it works, it keeps your messages in a temporary file on your computer, and your AI is told to delete it at the end. Folders you skip keep counts only. Unofficial, and not affiliated with Spotify.

## What's inside

- [`SKILL.md`](skills/wrapped/SKILL.md) contains the welcome, the three questions, and the workflow.
- [`reference.md`](skills/wrapped/reference.md) contains commands, detected tool/memory paths, settings, and card mappings.
- [`eval.md`](skills/wrapped/eval.md) contains the pass/fail checks run before showing your page.
- [`template.html`](skills/wrapped/assets/template.html) is the visual page, the plan view, and the recipe for web chats.
- [`sessions.py`](skills/wrapped/scripts/sessions.py) detects installed AI tools and memory files, counts messages and phrases, and saves monthly summaries.
- [`build.py`](skills/wrapped/scripts/build.py) validates your data and builds the page.
- [`.codex-plugin/plugin.json`](.codex-plugin/plugin.json) and [`build_plugin.py`](scripts/build_plugin.py) package the ChatGPT/Codex plugin.

## Want more great AI skills?

Check out [Behind the Craft](https://behindthecraft.com), my personal AI system with over a dozen other quality skills (like [`/human-review`](https://github.com/petergyang/human-review) and [`/no-ai-slop`](https://github.com/petergyang/no-ai-slop)) and courses.

Subscribe to my [YouTube channel](https://www.youtube.com/@PeterYangYT?sub_confirmation=1) and [newsletter](https://creatoreconomy.so) for practical AI tutorials and interviews.

## License

MIT
