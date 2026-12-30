# Wrapped

Create a beautiful year in review from your AI chats in **ChatGPT**, **Claude Code**, and **Antigravity**, and get a plan for what's next.

[Read the full launch post](https://creatoreconomy.so/p/use-my-free-wrapped-skill-to-review-your-year-and-plan)

https://github.com/user-attachments/assets/7d33c577-e7de-4e73-8aea-582ec8af5ab4

## Problem

If you talk to AI all day like me, your AI chats have more insights about you than any other app.

`/wrapped` finds 10+ unique insights across your AI chats and connected apps and presents them to you in a visually engaging way. Everything is private and local by default.

## How to install /wrapped

Paste this into ChatGPT, Claude Code, Antigravity, or your favorite coding agent:

```text
Install the /wrapped skill globally from https://github.com/petergyang/wrapped
```

You can also install it with `npx`:

```sh
npx skills add petergyang/wrapped --skill wrapped --global --yes
```

You need Python 3.9 or newer.

## How to use /wrapped

![Three cards from my 2026 Wrapped: what I asked AI about most, a pattern I might not have noticed, and my goal for 2027](assets/wrapped-three-cards.png)

Type this and answer a few questions:

```text
/wrapped
```

A few minutes later, you'll see a visual report with cards for:

1. **The numbers:** How many messages you sent AI, your longest streak, and more.
2. **What you built:** Your top projects and commits, month by month.
3. **Here's what you came to me for:** The topics you asked AI about most.
4. **Four moments from your year:** The big things you did during the year.
5. **If I could give you a new title:** A fun job title based on your chats.
6. **Something you might not have noticed:** A pattern hiding in your year.
7. **Your three suggested bets:** Where to focus to hit your goal in 2027.
8. **What to stop, and what to hand me:** Work to drop or give to AI in 2027.

You can also pick a year or month:

```text
/wrapped 2026
/wrapped november
```

Ask your agent to change anything you want, or click **Share this card** to turn a card into an image. To leave out a project or app, run `/wrapped settings`.

Note: Claude Code deletes old chats after 30 days by default. `/wrapped` can still count the messages you typed from Claude Code's prompt history, but not details like which models you used. Run `/wrapped` every month and it saves a short summary, so your year in review stays complete.

## Private and local by default

- **Your page stays on your computer.** Nobody else can see it unless you share it.
- **No server, account, or tracking.** The scripts that count your chats run on your computer.
- **Read only.** `/wrapped` never changes your chats or connected apps.

The AI you run it with still processes what it reads, like in any other chat. See [PRIVACY.md](PRIVACY.md) for details.

## What's inside

- [`SKILL.md`](skills/wrapped/SKILL.md) contains the questions and workflow.
- [`reference.md`](skills/wrapped/reference.md) contains commands, file paths, and settings.
- [`eval.md`](skills/wrapped/eval.md) contains the checks to run before showing your page.
- [`template.html`](skills/wrapped/assets/template.html) is the visual page and the writing guide for each card.
- [`sessions.py`](skills/wrapped/scripts/sessions.py) finds your AI tools and counts your chats.
- [`build.py`](skills/wrapped/scripts/build.py) checks the data and builds the page.

## Want more great AI skills?

Check out [Behind the Craft](https://behindthecraft.com), my personal AI system with over a dozen other quality skills (like [`/human-review`](https://github.com/petergyang/human-review) and [`/no-ai-slop`](https://github.com/petergyang/no-ai-slop)) and courses.

Subscribe to my [YouTube channel](https://www.youtube.com/@PeterYangYT?sub_confirmation=1) and [newsletter](https://creatoreconomy.so) for practical AI tutorials and interviews.

## License

MIT
