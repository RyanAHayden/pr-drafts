# pr-drafts

A [Claude Code](https://claude.com/claude-code) skill for contributing to other people's projects. Claude prepares the
pull requests; you review them on one page and send them yourself.

![The review page for an example PR: the PR and its conversation with Claude on the left, where an answer carries the change it made, the changed files, and every diff stacked, with changed lines marked](docs/screenshot.png)

![The description previewed as GitHub will show it, while stepping through the changes](docs/screenshot-preview.png)

What it does:

- **Reads the project first:** its contributing guide, recent merged PRs, the target branch, its formatter, and any
  stated position on AI-written code.
- **One branch per change in your fork,** branched from upstream, built and tested on its own, with commits authored by
  you.
- **Drafts that match the project,** with a testing line that says what was actually tested, where, and by whom.
- **A review page** in one self-contained HTML file, laid out like GitHub's PR page:
  - the PR on the left: the PRs in the order to send them, an editable title, and the description with
    Write / Preview tabs
  - the changed files (or the whole tree) in the middle
  - every diff stacked on the right, with collapsible files, a Viewed checkbox and expandable context
  - ↑ / ↓ step through every change without the page jumping around
  - double-click any name to see its definitions and every use, and search the code
  - a conversation in the PR column: ask Claude about the whole PR, one file, one block of changes or one line ("this is
    too complex"), see it working, and read its answer; it changes the branch, rebuilds the page and
    shows the change under its answer (when the page is published as a claude.ai artifact)
- **A send button** that opens GitHub's own new-PR form, filled in. Nothing is sent until you click
  *Create pull request*. Claude never opens the PR for you.

## Install

As a plugin:

```
/plugin marketplace add RyanAHayden/pr-drafts
/plugin install pr-drafts@pr-drafts
```

Or copy `skills/pr-drafts` into `~/.claude/skills/`.

Then ask for what you want, for example "let's send these fixes upstream as PRs" or "draft a PR to foo/bar for this
change".

## Using the page builder on its own

```bash
python3 skills/pr-drafts/scripts/build_page.py pr.json -o pr-review.html
python3 skills/pr-drafts/scripts/build_page.py --selftest
```

The manifest format is in [SKILL.md](skills/pr-drafts/SKILL.md#4-build-the-review-page). The builder needs only
Python 3 and git.

## License

MIT
