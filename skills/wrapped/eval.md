# Wrapped eval

Answer each check with pass or fail before showing the page. Fix any failure in the data, then rebuild.

## Evidence

1. Does every number come from `sessions.py`, a connector count, or a script, never an estimate?
2. Does every card cite a real count or two to three concrete examples?
3. Is `quote.text` something the user actually typed or said, under 20 words?
4. Are fields with no evidence left null or empty so their cards disappear?
5. Do month-to-date or year-to-date lines say "so far" where a reader could mistake them for a full period?

## Writing

1. Would any line fit a random stranger? If so, rewrite or cut it.
2. Do titles state literally what the card shows, with no slogans, metaphors, or AI filler?
3. Is `unnoticed` candid and grounded in evidence rather than flattering?
4. Is `letter.text` 3 to 5 short paragraphs in second person, with one honest observation and one next step?

## Plan quality

1. Did you proactively propose an evidence-backed Energy Audit, Stopping list, and Top 3 Bets for the user to confirm instead of asking blank-page questions (unless they requested a quick run)?
2. Does every item in `plan.bets` include a concrete Q1 or next-month milestone?
3. Does `plan.stop` name specific recurring commitments or habits to cut so the new bets fit?
4. If a prior `~/wrapped/plan-*.md` existed for this period, did you grade it in `prevPlan` using real evidence?

## Privacy

1. Are emails, phone numbers, secret keys, precise locations, and private confidences completely absent?
2. In `work only` mode, are personal topics (family, health, personal money, job search) left out of every card and people limited to work contacts?
3. In `work and personal` mode, is `"private": true` set on every card containing personal details so the Share dialog warns before posting?
4. Are private project or client names replaced with plain descriptions unless public or explicitly approved?

## Build

1. Did `build.py` exit cleanly with zero errors, and is every warning intentional?
2. Were `template.html`'s code and styling left untouched?
3. Was `~/wrapped/plan-<next>.md` written cleanly alongside `~/wrapped/wrapped-<period>.html`?
4. Did you list every person's name used and show `unnoticed` and `letter` in chat before anything is shared?
