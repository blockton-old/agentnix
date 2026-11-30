import json
import pytest
from agentnix.state.ownership import plan, Document, Link
from agentnix.state.generations import Transactions, text_change, materialize
from agentnix.state.lockfile import write_json
from agentnix.state.locking import locked
from agentnix.errors import StackError


def apply(state, documents, links=None, adopt=False):
    changes, summary = plan(state, documents, links or [], adopt=adopt)
    Transactions(state).commit(changes, label="test")
    return summary


def test_adoption_preserves_unmanaged_fields(tmp_path):
    target, state = tmp_path / "settings.json", tmp_path / "state"
    target.write_text('{"theme":"dark","login":{"token":"private-test-token"}}')
    doc = Document(target, {"theme": "light"})
    with pytest.raises(StackError, match="adoption"):
        plan(state, [doc], [])
    apply(state, [doc], adopt=True)
    assert json.loads(target.read_text()) == {
        "theme": "light",
        "login": {"token": "private-test-token"},
    }
    assert (state / "ownership.json").stat().st_mode & 0o777 == 0o600
    assert "private-test-token" not in (state / "ownership.json").read_text()
    apply(state, [])
    assert json.loads(target.read_text())["theme"] == "dark"


def test_external_managed_edit_rejected(tmp_path):
    target, state = tmp_path / "settings.json", tmp_path / "state"
    doc = Document(target, {"theme": "dark"})
    apply(state, [doc])
    target.write_text('{"theme":"external"}')
    with pytest.raises(StackError, match="externally"):
        plan(state, [doc], [])
    assert json.loads(target.read_text())["theme"] == "external"


def test_unmanaged_edits_survive_next_apply(tmp_path):
    target, state = tmp_path / "settings.json", tmp_path / "state"
    apply(state, [Document(target, {"theme": "dark"})])
    target.write_text('{"theme":"dark","newUserPreference":true}')
    apply(state, [Document(target, {"theme": "light"})])
    assert json.loads(target.read_text())["newUserPreference"] is True


def test_toml_comments_survive(tmp_path):
    target, state = tmp_path / "config.toml", tmp_path / "state"
    target.write_text('# User comment\nmodel = "old"\n[custom]\nvalue = 42\n')
    apply(state, [Document(target, {"model": "new"}, "toml")], adopt=True)
    assert "# User comment" in target.read_text()
    assert "value = 42" in target.read_text()


def test_foreign_symlink_is_not_replaced(tmp_path):
    target, original = tmp_path / "settings", tmp_path / "original"
    original.write_text("{}")
    target.symlink_to(original)
    with pytest.raises(StackError, match="symlink"):
        plan(tmp_path / "state", [Document(target, {"a": 1})], [], adopt=True)
    assert target.is_symlink()


def test_project_parent_symlink_cannot_redirect_managed_writes(tmp_path):
    project = tmp_path / "project"
    external = tmp_path / "outside"
    project.mkdir()
    external.mkdir()
    (project / ".pi").symlink_to(external)
    with pytest.raises(StackError, match="escapes the selected project"):
        plan(
            project / "state",
            [Document(project / ".pi/settings.json", {"a": 1})],
            [],
            project=project,
        )
    assert not (external / "settings.json").exists()


def test_project_rollback_refuses_legacy_transaction_on_user_lock(tmp_path):
    project = tmp_path / "project"
    state = project / "state"
    user_lock = tmp_path / "user.lock.json"
    Transactions(state).commit([text_change(user_lock, "legacy result")], label="legacy")
    with pytest.raises(StackError, match="outside the selected project"):
        Transactions(state, project).rollback()
    assert user_lock.read_text() == "legacy result"


def test_owned_link_removed_on_disable(tmp_path):
    target, source, state = tmp_path / "link", tmp_path / "source", tmp_path / "state"
    source.mkdir()
    apply(state, [], [Link(target, source)])
    assert target.resolve() == source
    apply(state, [])
    assert not target.is_symlink()


def test_transaction_rollback_restores_files_and_pointer(tmp_path):
    state, target = tmp_path / "state", tmp_path / "config"
    tx = Transactions(state)
    tx.commit([text_change(target, "before")], label="first")
    tx.commit([text_change(target, "after")], label="second")
    tx.rollback()
    assert target.read_text() == "before"


def test_interrupted_transaction_recovered(tmp_path):
    target, state = tmp_path / "config", tmp_path / "state"
    target.write_text("before")
    item = text_change(target, "after")
    write_json(state / "pending.json", {"status": "pending", "changes": [item]})
    materialize(target, item["after"])
    assert Transactions(state).recover()
    assert target.read_text() == "before"


def test_recovery_does_not_overwrite_concurrent_change(tmp_path):
    target, state = tmp_path / "config", tmp_path / "state"
    target.write_text("before")
    item = text_change(target, "after")
    write_json(state / "pending.json", {"status": "pending", "changes": [item]})
    target.write_text("external")
    with pytest.raises(StackError, match="Recovery conflict"):
        Transactions(state).recover()
    assert target.read_text() == "external"


def test_mutual_exclusion(tmp_path):
    with locked(tmp_path):
        with pytest.raises(StackError, match="Another"):
            with locked(tmp_path):
                pass


def test_repeat_apply_is_idempotent(tmp_path):
    doc, state = Document(tmp_path / "config.json", {"a": 1}), tmp_path / "state"
    apply(state, [doc])
    last = (state / "last.json").read_text()
    assert apply(state, [doc]) == []
    assert (state / "last.json").read_text() == last


def test_conflicting_generated_fields_and_links_are_rejected(tmp_path):
    from agentnix.state.ownership import Document, Link, plan
    from agentnix.errors import StackError
    import pytest

    target = tmp_path / "config.json"
    with pytest.raises(StackError, match="Conflicting generated settings"):
        plan(tmp_path / "state", [Document(target, {"a": 1}), Document(target, {"a": 2})], [])
    with pytest.raises(StackError, match="same content path"):
        plan(
            tmp_path / "state", [], [Link(target, tmp_path / "one"), Link(target, tmp_path / "two")]
        )


def test_partial_preview_preserves_other_owned_fields(tmp_path):
    from agentnix.state.ownership import Document, plan
    from agentnix.state.generations import Transactions
    import json

    target, state = tmp_path / "config.json", tmp_path / "state"
    changes, _ = plan(state, [Document(target, {"a": 1, "plugin": True})], [])
    Transactions(state).commit(changes, label="initial")
    changes, summary = plan(state, [Document(target, {"a": 2})], [], partial=True)
    document = next(c for c in changes if c["path"] == str(target))
    assert json.loads(document["after"]["value"]) == {"a": 2, "plugin": True}
    assert summary[0]["fields"] == ["a"]
