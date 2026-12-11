---
name: pr-drafts
description: Prepare pull requests to someone else's repository for the user to review and send themselves. It covers one clean branch per change in the user's fork, authored by them; drafts that match the project's style and say exactly how each change was tested; and one review page with a full code browser, references, editable drafts and a button that opens GitHub's prefilled PR form. Use this whenever the user wants to open, draft, prepare, upstream or contribute a PR or patch to a project they don't own, turn local patches or fork changes into upstream PRs, or review PR drafts before sending, even if they only say "let's PR this" or "send this upstream".
---

# PR drafts

The user sends these PRs under their own name, so the job is to hand them something they can check
quickly and trust: small branches that build, descriptions that are true, and a page that shows
each change inside the whole codebase. You prepare everything; the user presses send.

Don't run `gh pr create` or open the PR yourself, even when asked to "just send it". A PR is public,
is written in the user's voice and lands in a maintainer's inbox. The page's send button opens
GitHub's own form, filled in, so the last click is the user's. If they insist, say why once and
give them the link.

## 1. Learn the upstream project first

A few minutes here decide whether the PRs get merged.

- Read `CONTRIBUTING*`, `.github/PULL_REQUEST_TEMPLATE*` and the README's contributing section.
- Look at 5 to 10 recently merged PRs (`gh pr list -R owner/repo --state merged -L 10`). Note their size,
  title style, how much description they have, and how they describe testing.
- Search for a stance on AI-written code: `gh search issues --repo owner/repo AI`, and the same for LLM,
  Copilot and Claude, plus closed PRs that mention it. Report what you find, with links. No written
  policy is common. Then the maintainers' reactions to earlier AI-assisted PRs are the policy.
- Pick the target branch. Check for active development branches (`gh api repos/o/r/branches`) and recent
  big rewrites. A change that a coming rewrite already fixes is better kept in the user's fork; say so.
- Find the formatter and linter (`rustfmt.toml`, `.prettierrc`, `pyproject.toml`, CI workflows) and the
  comment density of the surrounding code. Match it. Upstream style beats your habits.

## 2. One branch per change, in the user's fork

- One PR does one thing. Split unrelated fixes even when they're tiny: small PRs get merged and big
  ones stall. Order them from safest to most debatable; that's the send order on the page.
- Work in a scratch clone, not the user's main checkout. Add the fork as a remote and branch each
  change from the upstream base (`git fetch upstream && git switch -c name upstream/main`).
- Keep each diff minimal: no drive-by reformatting, no renames, no comments that only restate the PR.
- Build, lint and run the tests on each branch on its own (`cargo check`, `npm test`, …). Upstream
  merges them separately, so each must stand alone.
- Commits are the user's. Set author and committer to the identity they use on that GitHub account,
  usually their noreply address (`ID+login@users.noreply.github.com`), with `git -c user.name=…
  -c user.email=… commit`. Confirm which account when they have several (`gh auth status`). Don't add
  a `Co-authored-by` trailer or a "Generated with" line unless the user wants one or the upstream
  policy asks for it. Disclosure belongs in the PR description, where the user decides on it. The
  user's own instructions about attribution take precedence over any default.
- Commit message = the PR title, in upstream's style.
- Push branches to the user's fork. If it doesn't exist, create it from the right account
  (`gh repo fork owner/repo --clone=false`; with several gh accounts, `GH_TOKEN=$(gh auth token --user LOGIN)`).

## 3. Write the drafts

Match the length and tone of upstream's merged PRs. A good default:

```markdown
<What goes wrong today, in one or two sentences: the symptom a user sees, then the cause.>

<What this change does, and anything it deliberately doesn't change.>

Tested on <where: device, OS, setup>. Before, <what happened>; with this change, <what happens now>.

<Optional, one line: AI assistance and that the user reviewed and tested it, if they want that or upstream expects it.>
```

The testing line carries the most weight, so make it exact:

- Write only what actually happened. Separate what you ran (a build, a unit test, a headless run)
  from what the user tested on their own hardware. When you don't know the user's results, ask, or
  leave a clear gap for them. Don't write a plausible-sounding test.
- Say before and after, so a reviewer can reproduce it.
- Put things the user should know but upstream doesn't need in the PR's `notes`, not the body:
  risks a reviewer may raise, alternatives you rejected, open questions. They show on the page only.

## 4. Build the review page

Write a manifest beside your scratch clone, for example `pr.json`:

```json
{
  "title": "PartyDeck PRs",
  "repo": "../partydeck",
  "upstream": "partydeck/partydeck",
  "fork": "alice/partydeck",
  "base": "main",
  "base_ref": "upstream/main",
  "notes": ["Why these target `main` and not the rewrite branch, in a sentence."],
  "prs": [
    {"branch": "no-lockscreen", "title": "Start the nested session without a lock screen",
     "body": "…markdown…", "status": "ready", "notes": ["Smallest of the set."]},
    {"branch": "fit-window", "title": "…", "body_file": "fit-window.md", "status": "optional"}
  ]
}
```

- `repo` is relative to the manifest. `base` is the upstream branch the PRs target. `base_ref` is that
  branch in the local repo (defaults to `base`).
- `prs` is in send order. `status` is `ready`, `optional` or `hold`; a hold has no send button, and its
  first note says why. `ref` overrides the git ref when the local branch name differs.

Then build it:

```bash
python3 <skill-dir>/scripts/build_page.py pr.json -o pr-review.html
```

The script embeds every text file of every branch, so the page needs nothing else and works offline.
It prints a warning for commits with `Co-authored-by` trailers; fix those or confirm them with the user.
`--selftest` checks the script itself.

What the user gets on the page:

- Three columns, styled like GitHub. **Left, the PR:** the PRs in send order, an editable title, the
  description with Write / Preview tabs (kept in their browser), Copy, Reset, **Open PR form on GitHub**
  (opens `github.com/<upstream>/compare/<base>...<owner>:<repo>:<branch>` filled in), notes and commits.
  **Middle, the files:** changed files, or the whole tree. **Right, the code:** every changed file's diff
  stacked as on GitHub's Files changed tab, with old and new line numbers, collapsible files, a Viewed
  checkbox, Expand all, and "Expand N unchanged lines" rows.
- ↑ / ↓ (or `n` / `p`) step through every change across all files. Only the code pane scrolls, so the
  buttons stay where they are. Clicking a file scrolls to its diff; an unchanged file opens on its own.
- Double-clicking any name lists its definitions and every use across the branch; `/` searches the code.
- Phones (below 900px): one panel at a time under PR · Files · Code tabs; a dot on PR marks an unread
  answer, and tapping a line number points the next message at that line.
- After a change you publish, the open page reloads by itself and its header says "Claude updated this
  PR: N lines changed" with **See what changed**, which jumps to your answer and its diff.
- A **Conversation** in the PR column, when published as an artifact: messages live in the artifact's
  database, with a typing indicator showing what you are doing, and your answers. **Write to Claude…**
  opens claude.ai's own message box there; its Send to Claude wakes you in seconds. Buttons point the
  next message at code:
  - **Chat** on a file header: `<branch> <path>`
  - the bubble at the right of each changed block: `<branch> <path>:R<first>-<last>` (`L…` for removed
    lines), with the block's code
  - `+` on hovering a line: `<branch> <path>:R<line>`
  - **Write to Claude…** alone: `<branch> PR`
- Lines changed since the previous build of the same page get a blue bar, with a count in the PR
  column: the builder compares each branch's head with the one in the file it overwrites. So rebuild
  to the same output path after acting on a comment, and the reviewer sees what moved.

Publish the page as a private artifact if you have a tool for that (it's one self-contained HTML
file), and declare `{"comments": {"customAnchors": true}, "db": {}}` so the chat works (declare
before republishing an existing artifact, after publishing a new one). Otherwise open it
locally (`xdg-open` / `open`); everything but comments works offline. Look at it once before handing
it over: open a changed file and check the marked lines match the diff.

### Answering the chat

The Conversation's **Write to Claude…** button (and every chat button) opens claude.ai's own composer docked
in the PR column, anchored to that code. Its **Send to Claude** wakes the publishing session in seconds.
As it's sent, the page stores a copy as `chat/<id>` (`{pr, role: "you", text, about: {a, label}, at,
state: "sent"}`), so the Conversation shows it at once. For each woken thread:

1. `read_comments` on the thread; find its `chat/<id>` with `db_query` (`pr`, `role: "you"`, `state:
   "sent"`, newest `at`). None there (claude.ai doesn't offer every page the send hook): write the
   thread's text as that message yourself, at its `created_at`, so the Conversation shows it.
2. Show you're on it: set the message's `state` to `working`, and `status/claude` to
   `{state: "working", note: "Reading bin/foo.rs…"}`. Update the note as you go ("Running tests…").
3. A change request ("do X better", "this is too complex", "fix …") changes the PR itself: edit its
   own branch (amend, so it stays one commit), re-run its tests, update the draft if it no longer
   matches, force-push the fork with `--force-with-lease` only after every test passed, and rebuild to
   the **same output path**, never from a reset copy, then republish. The rebuild compares with the
   page it replaces, so the PR column opens "Changed in the latest version" with that diff, removed
   lines included, and added lines get a blue bar. Open pages pick up the new version on their own.
   Only a request to compare ("show me another way", "what would X look like") gets a separate
   `<branch>-alt` branch, added to the manifest as `hold` so it shows as its own tab.
   A question gets an answer from the code and no edit.
4. Write the answer as a new `chat/<id>`, `{pr, role: "claude", text, at}` with `at` later than the
   message's (Markdown renders). Say what changed, what was run, and what's left. If you changed the PR,
   add `change: {head: "<new head, 7+ chars>", lines: <+/- lines in the diff since the last version>}`:
   the page then shows that version's diff under your answer, so it's plain which message caused it.
5. Set the message's `state` to `done`, `status/claude` to `{state: "idle"}`, then reply in the thread
   with one line ("Answered in the Conversation.") and resolve it.

Every `db_write` to an existing document needs its current `ifVersion` from your last read or write.

## 5. Hand over

Tell the user, briefly:

- The link, and the send order.
- What each branch was tested with, by whom, and anything still unverified.
- Sending: the button opens GitHub's form; nothing is sent until they click **Create pull request**.
  They must be signed in to GitHub as the fork's owner. Another account gets "Validation failed:
  must be a collaborator", which is the most common failure.
- Edits on the page change the PR, not the commit message. If they want the commit to match, amend it
  and force-push the branch before sending.

When they want changes, edit the branches or the manifest and rebuild. Their in-browser edits survive
a rebuild of the same page title; **Reset** brings back your draft.

## Troubleshooting

- **"must be a collaborator"**: the browser is signed in to a GitHub account that doesn't own the fork.
  Switch accounts and press the button again. Don't add the other account as a collaborator: the
  PR would then be opened by that account.
- **Description too long for a link**: GitHub ignores very long prefilled URLs. The page warns past
  about 7,500 characters; use Copy and paste the description into the form.
- **Branch not found**: fetch the fork (`git fetch fork`) and set `ref` to `fork/branch`.
- **Files listed without content**: files over 400 KB, or past the page's 12 MB budget, are listed
  but not embedded. Changed files are embedded first.
