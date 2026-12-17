import datetime
from pathlib import Path

import pytest

from .conftest import load_script

backlog = load_script("backlog")

ITEM = '+++\ntitle = "{title}"\ntype = "{type}"\ncreated = 2026-12-01\n{extra}+++\n{body}'


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(backlog, "ROOT", tmp_path)
    monkeypatch.setattr(backlog, "BACKLOG", tmp_path / "backlog")
    monkeypatch.setattr(backlog, "CHANGES", tmp_path / "openspec" / "changes")
    for state in backlog.STATES:
        (tmp_path / "backlog" / state).mkdir(parents=True)
    return tmp_path


def item(
    repo: Path,
    state: str,
    name: str,
    extra: str = "",
    title: str = "Some item",
    kind: str = "idea",
    body: str = "\nbody\n",
) -> Path:
    path = repo / "backlog" / state / name
    path.write_text(ITEM.format(title=title, type=kind, extra=extra, body=body))
    return path


def plan(repo: Path, change: str, refs: str | None, archived: bool = False) -> Path:
    folder = repo / "openspec" / "changes" / ("archive" if archived else "") / change
    folder.mkdir(parents=True)
    key = "" if refs is None else f"backlog = {refs}\n"
    (folder / "plan.md").write_text(f'+++\nname = "{change}"\n{key}\n[created_by]\ntool = "x"\n+++\n\n# Plan\n')
    return folder / "plan.md"


def run(*argv: str) -> int:
    return backlog.main(list(argv))


def test_toml_frontmatter_roundtrip() -> None:
    data = {"title": 'A: "b" # c', "blocked_by": [1, 10], "created": datetime.date(2026, 12, 1)}
    text = backlog.dump_toml(data)
    assert backlog.load_toml(text) == data


def test_split_frontmatter() -> None:
    assert backlog.split_frontmatter("+++\na = 1\n+++\ntext") == ("a = 1", "text")
    assert backlog.split_frontmatter("no frontmatter") == (None, "no frontmatter")
    assert backlog.split_frontmatter("---\na: 1\n---\n") == (None, "---\na: 1\n---\n")  # YAML is not frontmatter here
    with pytest.raises(backlog.BacklogError):
        backlog.split_frontmatter("+++\ntitle = 'x'\n")


def test_load_toml_rejects_bad_toml() -> None:
    with pytest.raises(backlog.BacklogError, match="invalid TOML"):
        backlog.load_toml("a = [unclosed")


def test_item_meta_is_validated() -> None:
    ok = {"title": " Hello ", "type": "bug", "created": datetime.date(2026, 12, 1)}
    meta = backlog.ItemMeta.model_validate(ok)
    assert meta.title == "Hello" and meta.origin == "manual" and meta.blocked_by == []
    for bad in (
        {**ok, "type": "feature"},
        {**ok, "title": "  "},
        {**ok, "created": "yesterday"},
        {**ok, "blocked_by": ["7"]},  # numbers are integers, not text
        {**ok, "blocked_by": [0]},
        {**ok, "blocked_by": [1000]},
        {**ok, "colour": "red"},  # typos in keys are errors
        {**ok, "closed": "implemented"},  # closed without closed_at
    ):
        with pytest.raises(ValueError):
            backlog.ItemMeta.model_validate(bad)


def test_plan_meta_backlog_may_be_empty() -> None:
    assert backlog.PlanMeta.model_validate({"name": "x"}).backlog is None
    assert backlog.PlanMeta.model_validate({"backlog": []}).backlog == []
    with pytest.raises(ValueError):
        backlog.PlanMeta.model_validate({"backlog": ["007"]})


def test_new_numbers_items_and_slugs_titles(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "closed", "004-old.md", 'closed = "implemented"\nclosed_at = 2026-12-02\n')
    assert run("new", "--title", "Fix the Thing, now!", "--type", "bug") == 0
    assert capsys.readouterr().out.strip() == "backlog/inbox/005-fix-the-thing-now.md"
    assert 'title = "Fix the Thing, now!"' in (repo / "backlog/inbox/005-fix-the-thing-now.md").read_text()
    assert run("check") == 0


def test_new_quotes_awkward_titles(repo: Path) -> None:
    assert run("new", "--title", 'Fix: the "# thing"', "--type", "bug") == 0
    assert run("check") == 0
    assert run("list") == 0


def test_new_blocked_by_is_stored_as_numbers(repo: Path) -> None:
    item(repo, "inbox", "001-a.md")
    assert run("new", "--title", "Second", "--blocked-by", "1") == 0
    raw, _ = backlog.split_frontmatter((repo / "backlog/inbox/002-second.md").read_text())
    assert raw is not None
    assert backlog.load_toml(raw)["blocked_by"] == [1]
    assert run("check") == 0


def test_new_rejects_unknown_blocker(repo: Path) -> None:
    assert run("new", "--title", "x", "--blocked-by", "9") == 1


def test_check_rejects_bad_names_and_duplicates(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "inbox", "1-short.md")
    item(repo, "inbox", "002-ok.md")
    item(repo, "open", "002-dup.md")
    assert run("check") == 1
    err = capsys.readouterr().err
    assert "name must be `NNN-slug.md`" in err
    assert "id 002 is also used" in err


def test_check_closed_needs_reason(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "closed", "001-a.md")
    item(repo, "inbox", "002-b.md", 'closed = "discarded"\nclosed_at = 2026-12-02\n')
    assert run("check") == 1
    err = capsys.readouterr().err
    assert "closed items need" in err
    assert "only items in backlog/closed carry `closed`" in err


def test_check_reports_frontmatter_errors_per_field(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "inbox", "001-a.md", 'colour = "red"\n', kind="feature")
    assert run("check") == 1
    err = capsys.readouterr().err
    assert "ERROR" in err and "type:" in err and "colour:" in err


def test_item_with_errors_does_not_cascade(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "inbox", "001-a.md", kind="feature")
    plan(repo, "c", "[1]")
    assert run("check") == 1
    assert "unknown item" not in capsys.readouterr().err


def test_check_detects_blocked_by_cycle(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "inbox", "001-a.md", "blocked_by = [2]\n")
    item(repo, "inbox", "002-b.md", "blocked_by = [1]\n")
    assert run("check") == 1
    assert "cycle: 001 -> 002 -> 001" in capsys.readouterr().err


def test_plan_references(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "open", "001-a.md")
    item(repo, "closed", "002-b.md", 'closed = "discarded"\nclosed_at = 2026-12-02\n')
    plan(repo, "change-one", "[1, 2, 3]")
    assert run("check") == 1
    err = capsys.readouterr().err
    assert "unknown item 003" in err
    assert "item 002, which was discarded" in err
    assert "cites unknown item 001" not in err


def test_sync_closes_archived_and_opens_active(repo: Path) -> None:
    item(repo, "inbox", "001-a.md")
    item(repo, "open", "002-b.md")
    item(repo, "inbox", "003-c.md")
    plan(repo, "open-change", "[1]")
    plan(repo, "2026-12-03-done-change", "[2]", archived=True)
    assert run("check") == 1  # archived change cites an item that is still open
    assert run("sync") == 0
    assert (repo / "backlog/open/001-a.md").exists()
    assert (repo / "backlog/inbox/003-c.md").exists()
    closed = (repo / "backlog/closed/002-b.md").read_text()
    assert 'closed = "implemented"' in closed
    assert "closed_at = " in closed
    assert run("check") == 0


def test_sync_dry_run_changes_nothing(repo: Path) -> None:
    item(repo, "open", "001-a.md")
    plan(repo, "2026-12-03-done", "[1]", archived=True)
    assert run("sync", "--dry-run") == 0
    assert (repo / "backlog/open/001-a.md").exists()


def test_check_change_requires_the_backlog_key(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    plan(repo, "no-key", None)
    plan(repo, "empty", "[]")
    assert run("check", "--change", "no-key") == 1
    assert "missing `backlog`" in capsys.readouterr().err
    assert run("check", "--change", "empty") == 0
    assert "WARNING" in capsys.readouterr().err
    assert run("check", "--change", "empty", "--strict") == 1


def test_check_change_warns_about_open_blockers(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "open", "001-a.md", "blocked_by = [2]\n")
    item(repo, "open", "002-b.md")
    plan(repo, "c", "[1]")
    assert run("check", "--change", "c") == 0
    assert "blocked by open item(s) 002" in capsys.readouterr().err


def test_triage_opens_or_discards(repo: Path) -> None:
    item(repo, "inbox", "001-a.md")
    item(repo, "inbox", "002-b.md")
    assert run("triage", "1", "--open") == 0
    assert (repo / "backlog/open/001-a.md").exists()
    assert run("triage", "1", "--open") == 1  # no longer in inbox
    assert run("triage", "2", "--discard") == 0
    assert 'closed = "discarded"' in (repo / "backlog/closed/002-b.md").read_text()
    assert run("check") == 0


def test_triage_asks_when_no_decision_is_given(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    item(repo, "inbox", "001-a.md")
    item(repo, "inbox", "002-b.md")
    item(repo, "inbox", "003-c.md")
    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    answers(monkeypatch, "o", "d", "s")
    assert run("triage") == 0
    assert (repo / "backlog/open/001-a.md").exists()
    assert (repo / "backlog/closed/002-b.md").exists()
    assert (repo / "backlog/inbox/003-c.md").exists()


def test_triage_one_item_without_a_decision_asks(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    item(repo, "inbox", "001-a.md")
    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    answers(monkeypatch, "o")
    assert run("triage", "1") == 0
    assert (repo / "backlog/open/001-a.md").exists()


def test_triage_without_a_terminal_needs_a_number_and_a_decision(repo: Path) -> None:
    item(repo, "inbox", "001-a.md")
    assert run("triage") == 1
    assert run("triage", "--open") == 1


def test_close_an_open_item(repo: Path) -> None:
    item(repo, "open", "001-a.md")
    assert run("close", "001", "--reason", "implemented") == 0
    assert run("close", "001", "--reason", "discarded") == 1  # already closed
    assert 'closed = "implemented"' in (repo / "backlog/closed/001-a.md").read_text()


def test_list_hides_closed_and_marks_active(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "open", "001-a.md", title="Alpha")
    item(repo, "closed", "002-b.md", 'closed = "implemented"\nclosed_at = 2026-12-02\n', title="Beta")
    plan(repo, "c", "[1]")
    assert run("list") == 0
    out = capsys.readouterr().out
    assert "open, active" in out
    assert "Beta" not in out
    assert run("list", "--all") == 0
    assert "Beta" in capsys.readouterr().out


def test_item_numbers_are_validated(repo: Path) -> None:
    assert run("show", "abc") == 1
    assert run("show", "1000") == 1
    assert run("show", "5") == 1  # well formed, but missing


# `new` in the editor ---------------------------------------------------------------

GOOD = '+++\ntitle = "Drafted in the editor"\ntype = "idea"\ncreated = 2026-12-17\n+++\n\nbody text\n'
BAD = '+++\ntitle = ""\ntype = "feature"\ncreated = 2026-12-17\n+++\n\nbody\n'


@pytest.fixture
def editor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Fake $EDITOR: each launch replaces the file it is given with the next draft."""

    def install(*drafts: str) -> None:
        for i, draft in enumerate(drafts):
            (tmp_path / f"draft{i}").write_text(draft)
        script = tmp_path / "editor.sh"
        script.write_text(
            "#!/bin/sh\n"
            'n=$(cat "$0.n" 2>/dev/null || echo 0)\n'
            'cp "$(dirname "$0")/draft$n" "$1"\n'
            'echo $((n+1)) > "$0.n"\n'
        )
        script.chmod(0o755)
        monkeypatch.setenv("EDITOR", str(script))
        monkeypatch.delenv("VISUAL", raising=False)

    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    return install


def answers(monkeypatch: pytest.MonkeyPatch, *replies: str) -> list[str]:
    asked: list[str] = []
    queue = iter(replies)

    def fake_input(prompt: str = "") -> str:
        asked.append(prompt)
        return next(queue)

    monkeypatch.setattr("builtins.input", fake_input)
    return asked


def test_new_in_editor_saves_the_item(
    repo: Path, editor, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    editor(GOOD)
    answers(monkeypatch)
    assert run("new") == 0
    assert capsys.readouterr().out.strip() == "backlog/inbox/001-drafted-in-the-editor.md"
    assert "body text" in (repo / "backlog/inbox/001-drafted-in-the-editor.md").read_text()
    assert not (repo / "backlog/new.md").exists()
    assert run("check") == 0


def test_new_in_editor_is_named_after_the_title_and_drops_the_placeholder(
    repo: Path, editor, monkeypatch: pytest.MonkeyPatch
) -> None:
    editor(GOOD.replace("body text", f"{backlog.PLACEHOLDER}\nbody text"))
    asked = answers(monkeypatch)
    assert run("new") == 0
    assert asked == []  # nothing is asked after the editor closes
    saved = (repo / "backlog/inbox/001-drafted-in-the-editor.md").read_text()
    assert "body text" in saved and "Describe it" not in saved


def test_new_in_editor_starts_from_a_template_with_the_given_options(
    repo: Path, editor, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    item(repo, "open", "001-a.md")

    def spy(path: Path) -> bool:
        seen.append(path.read_text())
        path.write_text(GOOD)
        return True

    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    monkeypatch.setattr(backlog, "_run_editor", spy)
    assert run("new", "--type", "bug", "--blocked-by", "1") == 0
    assert 'type = "bug"' in seen[0] and "blocked_by = [1]" in seen[0] and 'title = ""' in seen[0]


def test_template_predefines_neither_type_nor_content(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def spy(path: Path) -> bool:
        seen.append(path.read_text())
        return True

    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    monkeypatch.setattr(backlog, "_run_editor", spy)
    answers(monkeypatch, "d")
    assert run("new") == 1  # the untouched template does not validate
    _, frontmatter, content = seen[0].split("+++\n")
    assert 'type = ""' in frontmatter
    assert '# origin = "manual"' in frontmatter  # not set unless asked for
    assert content.strip() == backlog.PLACEHOLDER


def test_new_in_editor_offers_to_edit_again(
    repo: Path, editor, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    editor(BAD, GOOD)
    asked = answers(monkeypatch, "e")
    assert run("new") == 0
    assert "type:" in capsys.readouterr().err
    assert "Edit it again or discard" in asked[0]
    assert (repo / "backlog/inbox/001-drafted-in-the-editor.md").exists()


def test_new_in_editor_can_discard(repo: Path, editor, monkeypatch: pytest.MonkeyPatch) -> None:
    editor(BAD)
    answers(monkeypatch, "x", "d")  # an answer outside the choices is asked again
    assert run("new") == 1
    assert not (repo / "backlog/new.md").exists()
    assert list((repo / "backlog/inbox").iterdir()) == []


def test_new_in_editor_rejects_an_untouched_template(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(backlog, "_is_tty", lambda: True)
    monkeypatch.setattr(backlog, "_run_editor", lambda path: True)  # closes without writing
    answers(monkeypatch, "d")
    assert run("new") == 1
    assert list((repo / "backlog/inbox").iterdir()) == []


def test_new_in_editor_rejects_unknown_blockers(repo: Path, editor, monkeypatch: pytest.MonkeyPatch) -> None:
    editor(GOOD.replace("+++\n\nbody", "blocked_by = [9]\n+++\n\nbody", 1))
    answers(monkeypatch, "d")
    assert run("new") == 1


def test_new_without_a_terminal_needs_a_title(repo: Path) -> None:
    assert run("new") == 1  # pytest has no tty
    assert run("new", "--body", "x") == 1


# links and comments ----------------------------------------------------------------


def test_links_are_extracted_and_must_exist(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    item(repo, "open", "001-a.md", body="See [[002]] and `[[009]]` in code.\n\n```\n[[008]]\n```\n")
    item(repo, "open", "002-b.md")
    assert run("check") == 0  # links in code are examples, not links
    loaded = backlog.load()
    assert loaded.by_id()[1].links == {2}
    assert run("show", "2") == 0
    assert "linked from: 001" in capsys.readouterr().out
    item(repo, "open", "001-a.md", body="\nGone: [[005]]\n")
    assert run("check") == 1
    assert "unknown item [[005]]" in capsys.readouterr().err


COMMENTS = (
    "\nBody.\n\n## Comments\n\n### 2026-12-10T14:03:00Z\n\nFirst.\n\n#### Detail\n\n"
    "### 2026-12-11T09:00:00Z\n\nSecond.\n"
)


def test_comments_are_parsed(repo: Path) -> None:
    item(repo, "open", "001-a.md", body=COMMENTS)
    (loaded_item,) = backlog.load().items
    assert [c.at.isoformat() for c in loaded_item.comments] == [
        "2026-12-10T14:03:00+00:00",
        "2026-12-11T09:00:00+00:00",
    ]
    assert "#### Detail" in loaded_item.comments[0].text
    assert run("check") == 0


@pytest.mark.parametrize(
    "bad",
    [
        "\n## Comments\n\n### yesterday\n\nx\n",  # not a timestamp
        "\n## Comments\n\n### 2026-12-10 14:03\n\nx\n",  # not RFC 3339 UTC
        "\n## Comments\n\n### 2026-13-10T14:03:00Z\n\nx\n",  # no such month
        "\n## Comments\n\nloose text\n\n### 2026-12-10T14:03:00Z\n\nx\n",
        "\n## Comments\n\n### 2026-12-11T09:00:00Z\n\nb\n\n### 2026-12-10T14:03:00Z\n\na\n",  # out of order
        "\n## Comments\n\n### 2026-12-10T14:03:00Z\n\nx\n\n## Other\n",  # level 2 heading inside
    ],
)
def test_bad_comments_are_rejected(repo: Path, bad: str) -> None:
    item(repo, "open", "001-a.md", body=bad)
    assert run("check") == 1


def test_comment_command_appends_with_a_timestamp(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    item(repo, "open", "001-a.md")
    assert run("comment", "1", "--body", "first [[001]]") == 0
    assert run("comment", "1", "--body", "second") == 0
    (loaded_item,) = backlog.load().items
    assert [c.text for c in loaded_item.comments] == ["first [[001]]", "second"]
    assert (repo / "backlog/open/001-a.md").read_text().count("## Comments") == 1
    assert run("comment", "1", "--body", "# bad heading") == 1
    assert run("comment", "1", "--body", " ") == 1
    assert run("comment", "1") == 1  # no terminal, no body
    assert run("check") == 0


def test_labels_github_and_prs_are_validated(repo: Path) -> None:
    item(repo, "open", "001-a.md", 'labels = ["roadmap", "web-ui"]\ngithub = 12\nprs = [34, 35]\n')
    assert run("check") == 0
    item(repo, "open", "002-b.md", 'labels = ["Not Valid"]\n')
    assert run("check") == 1


def test_dump_toml_keeps_lists_on_one_line_when_they_fit() -> None:
    import datetime
    import tomllib

    data = {
        "title": 'Quote " and \\ and é',
        "created": datetime.date(2026, 12, 1),
        "labels": ["a", "b"],
        "prs": [1, 2],
        "empty": [],
        "flag": True,
    }
    text = backlog.dump_toml(data)
    assert 'labels = ["a", "b"]\n' in text and "prs = [1, 2]\n" in text and "empty = []\n" in text
    assert tomllib.loads(text) == data
    long = {"labels": [f"label-number-{i}" for i in range(12)]}
    text = backlog.dump_toml(long)
    assert text.startswith("labels = [\n    ") and text.endswith(",\n]\n")
    assert tomllib.loads(text) == long
