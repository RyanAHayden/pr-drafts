#!/usr/bin/env python3
"""Build a self-contained PR review page from a manifest and a local git repo.

    build_page.py manifest.json [-o out.html]
    build_page.py --selftest

The manifest names the repo, the upstream and fork, and one entry per PR branch
(see SKILL.md). The page embeds each branch's whole tree as text, so it can be
browsed, searched and opened offline or as a hosted artifact.
"""
import argparse, json, pathlib, re, subprocess, sys, tempfile

MAX_FILE = 400_000      # bytes; bigger text files are listed but not embedded
MAX_TOTAL = 12_000_000  # bytes of embedded text, under a 16 MiB page cap
HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "page.html"


def git(repo, *args, data=None):
    cmd = ["git", "-C", str(repo), "-c", "core.quotePath=false",
           "-c", "diff.mnemonicPrefix=false", "-c", "diff.noprefix=false", *args]
    return subprocess.run(cmd, input=data, capture_output=True, check=True).stdout


def resolve(repo, ref):
    return git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}").decode().strip()


def parse_diff(text):
    """Unified -U0 diff -> {path: {"adds": [new line numbers], "dels": [[before, old_start, lines]]}}."""
    files, cur, hunk = {}, None, None
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            cur, hunk = None, None
        elif line.startswith("+++ ") and hunk is None:
            new = line[4:]
            path = None if new == "/dev/null" else new[2:]
            cur = files.setdefault(path or old_path, {"adds": [], "dels": []})
        elif line.startswith("--- ") and hunk is None:
            o = line[4:]
            old_path = None if o == "/dev/null" else o[2:]
        elif line.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            a, b, c, d = int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1)
            # removed lines sit before new line c, or after it when nothing was added
            hunk = {"new": c, "before": c if d else c + 1, "old": a, "dels": []}
            if b:
                cur["dels"].append([hunk["before"], a, hunk["dels"]])
        elif hunk is not None and cur is not None:
            if line.startswith("+"):
                cur["adds"].append(hunk["new"])
                hunk["new"] += 1
            elif line.startswith("-"):
                hunk["dels"].append(line[1:])
    for f in files.values():
        f["dels"] = [d for d in f["dels"] if d[2]]
    return files


def previous(out):
    """Each branch's head and fresh lines in the page this build replaces, if any."""
    try:
        html = pathlib.Path(out).read_text()
        data = json.loads(re.search(r"const DATA=(.*?);\n", html).group(1).replace("<\\/", "</"))
        return {p["branch"]: p for p in data["prs"]}
    except (OSError, AttributeError, ValueError, KeyError):
        return {}


def build(manifest_path, out):
    m = json.loads(pathlib.Path(manifest_path).read_text())
    prev = previous(out)
    repo = pathlib.Path(manifest_path).parent.joinpath(m.get("repo", ".")).resolve()
    base_ref = m.get("base_ref") or m["base"]
    blobs, need, warn = {}, {}, []   # need: sha -> (size, is_changed)
    prs = []
    for i, p in enumerate(m["prs"]):
        if "body_file" in p:
            p["body"] = pathlib.Path(manifest_path).parent.joinpath(p["body_file"]).read_text()
        head = resolve(repo, p.get("ref", p["branch"]))
        if not head:
            sys.exit(f"branch not found in {repo}: {p.get('ref', p['branch'])}")
        base = git(repo, "merge-base", base_ref, head).decode().strip()
        log = git(repo, "log", "--format=%H%x00%an%x00%ae%x00%s%x00%(trailers:key=Co-authored-by,valueonly,separator=%x2C)%x01",
                  f"{base}..{head}").decode()
        commits = [dict(zip(["sha", "author", "email", "subject", "coauthors"], c.strip("\n").split("\0")))
                   for c in log.split("\1") if c.strip()]
        for c in commits:
            c.pop("email")  # keep addresses off the page
        status = {}
        ns = git(repo, "diff", "--name-status", "-z", "-M", base, head).decode().split("\0")
        k = 0
        while k < len(ns) - 1:
            st = ns[k]
            if st[0] in "RC":
                status[ns[k + 2]] = {"status": st[0], "old": ns[k + 1]}
                k += 3
            else:
                status[ns[k + 1]] = {"status": st[0]}
                k += 2
        hunks = parse_diff(git(repo, "diff", "-U0", "-M", "--no-color", "--no-ext-diff", base, head).decode("utf-8", "replace"))
        tree = {}
        for row in git(repo, "ls-tree", "-r", "-z", "-l", head).decode().split("\0"):
            if not row:
                continue
            meta, path = row.split("\t", 1)
            _, kind, sha, size = meta.split()
            if kind != "blob":
                continue
            tree[path] = sha
            need[sha] = (int(size), need.get(sha, (0, False))[1] or path in status)
        files = []
        for path, s in status.items():
            h = hunks.get(path, {"adds": [], "dels": []})
            f = {"path": path, **s, "adds": h["adds"], "dels": h["dels"],
                 "add": len(h["adds"]), "del": sum(len(d[2]) for d in h["dels"])}
            if s["status"] == "D":  # show the removed file from the base tree
                sha = git(repo, "rev-parse", f"{base}:{path}").decode().strip()
                tree[path] = sha
                need[sha] = (int(git(repo, "cat-file", "-s", sha)), True)
            files.append(f)
        files.sort(key=lambda f: f["path"])
        # Lines added or changed since the page this one replaces, so a reviewer sees what moved
        # after their comment. A rebuild of the same head keeps the marks it had.
        old = prev.get(p["branch"], {})
        # rev is that change as a diff, removed lines included, shown at the top of the PR.
        fresh, since, rev = {}, "", ""
        if old.get("head") == head:
            fresh, since, rev = old.get("fresh", {}), old.get("since", ""), old.get("rev", "")
        elif old.get("head") and resolve(repo, old["head"]):
            since = old["head"]
            d = parse_diff(git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", since, head).decode("utf-8", "replace"))
            fresh = {path: h["adds"] for path, h in d.items() if path and h["adds"] and path in tree}
            rev = git(repo, "diff", "-U2", "--no-color", "--no-ext-diff", since, head).decode("utf-8", "replace")
            # ponytail: capped; past it the page says so and the blue bars still mark every added line
            rev = rev if len(rev) <= 40000 else rev[:40000] + "\n… (cut: see the files)\n"
        prs.append({**{k: p.get(k, "") for k in ("branch", "title", "body", "status")}, "notes": p.get("notes", []),
                    "base": base, "head": head, "commits": commits, "files": files, "tree": tree,
                    "fresh": fresh, "since": since, "rev": rev})
        if any(c["coauthors"] for c in commits):
            warn.append(f"{p['branch']}: has Co-authored-by trailers")
    # changed files first, then smallest first, until the budget runs out
    total = 0
    order = sorted(need.items(), key=lambda kv: (not kv[1][1], kv[1][0]))
    for sha, (size, changed) in order:
        if size > MAX_FILE and not changed:
            continue
        if total + size > MAX_TOTAL:
            break
        blobs[sha] = None
        total += size
    shas = list(blobs)
    if shas:
        raw = git(repo, "cat-file", "--batch", data=("\n".join(shas) + "\n").encode())
        pos = 0
        for sha in shas:
            nl = raw.index(b"\n", pos)
            size = int(raw[pos:nl].split()[2])
            body = raw[nl + 1:nl + 1 + size]
            pos = nl + 2 + size
            blobs[sha] = None if b"\0" in body[:8000] else body.decode("utf-8", "replace")
    skipped = sum(1 for s in need if s not in blobs)
    if skipped:
        warn.append(f"{skipped} files over {MAX_FILE // 1000} KB (or past the page budget) listed without content")
    data = {"title": m.get("title", "Pull requests"), "upstream": m["upstream"], "fork": m["fork"],
            "base": m["base"], "notes": m.get("notes", []), "prs": prs, "blobs": blobs}
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text().replace("__TITLE__", escape(data["title"])).replace("/*__DATA__*/null", js)
    pathlib.Path(out).write_text(html)
    print(f"wrote {out}: {len(prs)} PRs, {len(blobs)} files, {len(html) // 1024} KiB")
    for w in warn:
        print("warning:", w)


def escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def selftest():
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d)
        run = lambda *a: git(r, *a)
        run("init", "-q", "-b", "main")
        run("config", "user.name", "T"); run("config", "user.email", "t@example.com")
        (r / "a.rs").write_text("fn one() {}\nfn two() {}\nfn three() {}\n")
        (r / "gone.txt").write_text("bye\n")
        run("add", "."); run("commit", "-qm", "base")
        run("checkout", "-qb", "feat")
        (r / "a.rs").write_text("fn one() {}\nfn three() {}\nfn four() {}\n")
        (r / "gone.txt").unlink()
        run("add", "-A"); run("commit", "-qm", "change", "-m", "Co-authored-by: X <x@example.com>")
        man = {"repo": ".", "upstream": "up/r", "fork": "me/r", "base": "main",
               "prs": [{"branch": "feat", "title": "T", "body": "B </script>", "status": "ready"}]}
        (r / "pr.json").write_text(json.dumps(man))
        build(r / "pr.json", r / "out.html")
        html = (r / "out.html").read_text()
        data = json.loads(re.search(r"const DATA=(.*?);\n", html).group(1).replace("<\\/", "</"))
        f = {x["path"]: x for x in data["prs"][0]["files"]}
        assert f["a.rs"]["adds"] == [3], f["a.rs"]
        assert f["a.rs"]["dels"] == [[2, 2, ["fn two() {}"]]], f["a.rs"]
        assert f["gone.txt"]["status"] == "D" and data["blobs"][data["prs"][0]["tree"]["gone.txt"]] == "bye\n"
        assert data["prs"][0]["commits"][0]["coauthors"], "co-author trailer not detected"
        assert "</script>" not in html.split("const DATA=")[1].split(";\n")[0]
        assert data["prs"][0]["fresh"] == {}, "a first build has nothing fresh"
        (r / "a.rs").write_text("fn one() {}\nfn three() {}\nfn four() {}\nfn five() {}\n")
        run("commit", "-qam", "more")
        build(r / "pr.json", r / "out.html")
        data = json.loads(re.search(r"const DATA=(.*?);\n", (r / "out.html").read_text()).group(1).replace("<\\/", "</"))
        assert data["prs"][0]["fresh"] == {"a.rs": [4]}, data["prs"][0]["fresh"]
        assert "+fn five() {}" in data["prs"][0]["rev"], data["prs"][0]["rev"]
        (r / "a.rs").write_text("fn one() {}\nfn three() {}\nfn four() {}\n")
        run("commit", "-qam", "drop five")
        build(r / "pr.json", r / "out.html")
        data = json.loads(re.search(r"const DATA=(.*?);\n", (r / "out.html").read_text()).group(1).replace("<\\/", "</"))
        assert data["prs"][0]["fresh"] == {} and "-fn five() {}" in data["prs"][0]["rev"], "a removal alone still shows"
        build(r / "pr.json", r / "out.html")
        data = json.loads(re.search(r"const DATA=(.*?);\n", (r / "out.html").read_text()).group(1).replace("<\\/", "</"))
        assert data["prs"][0]["fresh"] == {} and "-fn five() {}" in data["prs"][0]["rev"], "a rebuild of the same head keeps its marks"
        print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", nargs="?")
    ap.add_argument("-o", "--out", default="pr-review.html")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest() if a.selftest else build(a.manifest, a.out) if a.manifest else ap.error("manifest required")
