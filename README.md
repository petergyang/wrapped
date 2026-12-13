# Wrapped

Turn your month or year of work into a Wrapped-style story, built from your AI chats, coding agents, calendar, meetings and the other tools you use.

![Tapping through a December Wrapped](assets/wrapped-demo.gif)

## Problem

Every Wrapped for AI counts the same things: tokens, models, streaks. They miss what you actually did, like the projects you shipped, the people you worked with and the habits you didn't notice.

They also only work once a year. Claude Code deletes your sessions after 30 days by default, so by December most of your year is already gone.

## What /wrapped does

/wrapped reads your month or your year and turns it into full-screen cards you tap through:

- **The numbers:** messages, active days, streaks and when you work, counted exactly by a script.
- **About you:** a real quote, the move you made over and over, the opinion you kept defending, and a suggested job title.
- **Your work:** your biggest moments, your most-used skills, and charts from tools like git and your calendar.
- **Your people:** who you worked with most, plus a few thank-yous.
- **Looking back:** something you might not have noticed, how the way you work changed, and three things to hand to AI next.
- **A letter from your AI** to close it out.

Every card needs evidence. If a line would fit anyone, the skill rewrites it or cuts it.

Run it every month and it keeps a small summary of each one, so your year review is complete even after your agents delete their logs.

## How to install /wrapped

Paste this into Claude Code, Codex, or your favorite coding agent:

```text
Install the /wrapped skill globally from https://github.com/petergyang/wrapped
```

You can also install it with `npx`:

```sh
npx skills add petergyang/wrapped --skill wrapped --global --yes
```

It needs Python 3.9 or newer and nothing else.

## How to use /wrapped

```text
/wrapped
```

The first time, it shows the sources it found (chats, Claude Code, Codex, git, calendar, meeting notes, email, Slack) and asks:

1. Month to date or year to date?
2. Which sources to include, plus any folder or doc you want added
3. Work only, or work and personal life?
4. First names for the people in your year, or no names?

It saves your answers, so later runs just ask month or year. You can also name a period:

```text
/wrapped november
/wrapped 2026
```

When it's done, your page opens in your browser.

![Cards from a real December Wrapped: the numbers, a suggested job title, and something you might not have noticed](assets/wrapped-cards.png)

Before you share anything, it lists every name it used and shows you the most personal cards so you can cut what you want. **Share this card** turns any card into an image you can post.

No coding agent? Open the [example](https://claude.ai/artifact/DsQaAY1EN1jZvYrXfPkE3A), click **Make Your Own Wrapped**, and paste the prompt into Claude.

## Privacy

Everything runs on your computer. Your agents' logs are read, never changed. The monthly summaries hold counts, folder names, skill names and short phrases you repeat, never your full prompts. In work-only mode you pick personal folders to leave out, and they're left out of every count. Connectors are read-only, and nothing is shared unless you share it. Unofficial, and not affiliated with Spotify.

## What's inside

- [`SKILL.md`](skills/wrapped/SKILL.md) contains onboarding and the workflow.
- [`reference.md`](skills/wrapped/reference.md) contains the commands, the settings file, and how counts map to cards.
- [`eval.md`](skills/wrapped/eval.md) contains the checks the skill runs before showing your page.
- [`template.html`](skills/wrapped/assets/template.html) is the page, with the writing rules and card fields inside it.
- [`sessions.py`](skills/wrapped/scripts/sessions.py) counts your Claude Code and Codex sessions and saves monthly summaries.
- [`build.py`](skills/wrapped/scripts/build.py) checks your data and builds the page.

## Want more great AI skills?

Become a paid member at [Behind the Craft](https://behindthecraft.com) to get all my AI skills, $600+ in AI tool discounts, and my personal AI course.

Subscribe to my [YouTube channel](https://www.youtube.com/@PeterYangYT?sub_confirmation=1) and [newsletter](https://creatoreconomy.so) for practical AI tutorials and interviews.

## License

MIT
