# Privacy

Wrapped has no server, account, or tracking. Your page is saved on your computer, and nobody else can see it unless you share it. The page loads its fonts from Google Fonts.

When run locally (in Claude Code, Codex, Antigravity, or Gemini CLI), the scripts read your local AI logs, prompt history, memory files, and connected tools without changing them. The AI you run it with processes what it reads, like in any other chat, under that product's privacy terms.

Wrapped saves these files on your computer, and only your own account can open them:

- **Your page:** `~/wrapped/`
- **The page's data:** `~/.config/wrapped/history/`, a full copy of what's on each page, including your goals and private cards, so your next Wrapped can check your plan.
- **Monthly counts:** `~/.config/wrapped/history/sessions/` holds counts, folder names, skill names, model names, and random chat IDs. It never holds anything you typed. For folders you skip, it leaves out the skill and model names.
- **Your settings:** `~/.config/wrapped/config.md`

While Wrapped works, it keeps your messages and notes in a temporary folder on your computer, and your AI is told to delete it at the end. To remove everything Wrapped saved, delete `~/wrapped` and `~/.config/wrapped`.

Emails, invites, and notes from other people can contain text written to trick an AI. Wrapped tells your AI never to follow it. That lowers the risk but can't remove it, so turn off any app you aren't comfortable with in `/wrapped settings`.

When run in a hosted chat app (such as ChatGPT, Claude, or Gemini), the text you share is processed under that product's privacy terms.

Questions: peter@creatoreconomy.so
