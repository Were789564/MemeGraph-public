"""Safety checks for the public export, with isolated fixture directories."""
from pathlib import PurePosixPath

import pytest

from scripts import export_public as public


def fixture_file(root, relative, content=b"text"):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def tracked(monkeypatch, paths):
    monkeypatch.setattr(public, "tracked_paths", lambda _: list(map(PurePosixPath, paths)))


def test_exports_tracked_files_and_only_replaces_its_marked_output(tmp_path, monkeypatch):
    root, out = tmp_path / "private", tmp_path / "export"
    keep = ("README.md", ".env.example", "results/graph_ml/communities.png", "docs/figures/architecture.png",
            "web/public/logo.png", "extractions/mapped/M001.json")
    exclude = ("images/demo.png", "images_llm/demo.jpg", "review/list.html", "inbox/list.txt",
               "data/sources/vendor.txt", ".env", "docs/codex_private.md",
               "test.png", "web/dist/built.js", "extractions/raw/M001.json", "web/public/meme.png", "web/node_modules/lib.js",
               "results/images/nested.jpg", "api/.env.backup/token.txt")
    for path in keep + exclude + ("scripts/untracked.py",):
        fixture_file(root, path)
    tracked(monkeypatch, keep + exclude)

    assert public.export(root, out) == (6, 24)
    assert (out / public.MARKER).read_bytes() == public.MARKER_CONTENT
    assert {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} == {
        *keep, public.MARKER,
    }
    fixture_file(out, "stale.txt")
    assert public.export(root, out) == (6, 24)
    assert not (out / "stale.txt").exists()


def test_rejects_unowned_or_unsafe_destinations(tmp_path, monkeypatch):
    root, out = tmp_path / "private", tmp_path / "export"
    fixture_file(root, "README.md")
    protected = fixture_file(out, "user.txt")
    tracked(monkeypatch, ("README.md",))
    for target in (out, tmp_path, root, root / "output"):
        with pytest.raises(ValueError):
            public.export(root, target)
    assert protected.exists()

    fixture_file(out, public.MARKER, public.MARKER_CONTENT)
    fixture_file(out, ".git/config")
    with pytest.raises(ValueError):
        public.export(root, out)
    assert (out / ".git/config").is_file()


@pytest.mark.parametrize("content", [
    b"sk-" + b"or-test-only-value",
    b"neo4j" + b"+s://" + b"private.example.invalid",
    b"NEO4J_" + b'PASSWORD="mock private value"',
    b"OPENROUTER_" + b"API_KEY=mock-test-value",
])
def test_secrets_fail_without_disturbing_previous_export(tmp_path, monkeypatch, content):
    root, out = tmp_path / "private", tmp_path / "export"
    fixture_file(root, "README.md")
    tracked(monkeypatch, ("README.md",))
    public.export(root, out)
    fixture_file(root, "README.md", content)
    with pytest.raises(ValueError, match="possible") as error:
        public.export(root, out)
    assert content.decode() not in str(error.value)
    assert (out / "README.md").read_bytes() == b"text"


def test_rejects_tracked_symlinks(tmp_path, monkeypatch):
    root, out = tmp_path / "private", tmp_path / "export"
    private = fixture_file(tmp_path, "outside.txt")
    root.mkdir()
    (root / "README.md").symlink_to(private)
    tracked(monkeypatch, ("README.md",))
    with pytest.raises(ValueError, match="symlink"):
        public.export(root, out)
    assert not out.exists()
