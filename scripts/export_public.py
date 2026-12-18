"""Copy tracked, publishable project files into a checked directory outside this repository."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MARKER = ".memegraph-public-export"
MARKER_CONTENT = b"MemeGraph public export v1\n"
PUBLIC_DIRS = {"api", "data", "docs", "extractions", "memegraph", "ontology",
               "prompts", "queries", "results", "scripts", "tests", "web"}
PUBLIC_ROOT_FILES = {".env.example", ".gitignore", "README.md", "README.zh-TW.md", "requirements.txt",
                     "LICENSE", "LICENSE.md", "LICENSE.txt"}
PRIVATE_DIRS = {"images", "images_llm", "image", "imgs", "inbox", "review", "thumbnails",
                "thumbs", "node_modules", "dist", "__pycache__", ".git", ".venv",
                ".codex", ".agents", ".aws"}
# Internal documents (names listed in the private repository) stay out of the export.
PRIVATE_DOCS: set[str] = set()
# Our own artwork (logo, browser icon); meme images are never exported.
PUBLIC_IMAGES = {"web/public/logo.png", "web/public/favicon.png"}
RASTER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico", ".tif", ".tiff"}
KEY_EXTENSIONS = {".key", ".pem", ".p12", ".pfx", ".jks", ".ppk"}
PLACEHOLDERS = {
    b"openrouter": {b"sk-or-change-me", b"sk-or-..."},
    b"openrouter assignment": {b"", b"sk-or-change-me", b"sk-or-..."},
    b"uri": {b"neo4j+s://xxxxxxxx.databases.neo4j.io"},
    b"password": {b"", b"change-me"},
}
SECRET_PATTERNS = {
    b"openrouter": re.compile(rb"sk-or-[A-Za-z0-9_.-]+", re.I),
    b"openrouter assignment": re.compile(
        rb"""(?im)^[ \t]*(?:export[ \t]+)?OPENROUTER_API_KEY[ \t]*=[ \t]*(?:"([^"\r\n]*)"|'([^'\r\n]*)'|([^\s`'"#]*))"""
    ),
    b"uri": re.compile(rb"""neo4j(?:\+s(?:sc)?)?://[^\s<>"'`|,;)]+""", re.I),
    b"password": re.compile(
        rb"""(?im)\bNEO4J_PASSWORD[ \t]*=[ \t]*(?:"([^"\r\n]*)"|'([^'\r\n]*)'|([^\s`'"]*))"""
    ),
}


def excluded(path: PurePosixPath) -> bool:
    parts = tuple(part.lower() for part in path.parts)
    name = parts[-1]
    if set(parts[:-1]) & PRIVATE_DIRS:
        return True
    if any(part.startswith(".env") for part in parts) and path != PurePosixPath(".env.example"):
        return True
    if path.suffix.lower() in KEY_EXTENSIONS or name in {"test.png", ".git", MARKER}:
        return True
    if parts[:2] == ("data", "sources"):
        return True
    if parts[0] == "docs" and (name in PRIVATE_DOCS or name.startswith("codex_")):
        return True
    if parts[:2] == ("extractions", "raw"):
        return True
    if path.suffix.lower() in RASTER_EXTENSIONS:
        return not (parts[0] == "results" or parts[:2] == ("docs", "figures") or path.as_posix() in PUBLIC_IMAGES)
    if len(parts) == 1:
        return path.name not in PUBLIC_ROOT_FILES
    return parts[0] not in PUBLIC_DIRS


def tracked_paths(root: Path):
    raw = subprocess.check_output(["git", "ls-files", "--cached", "-z"], cwd=root)
    return [PurePosixPath(os.fsdecode(path)) for path in sorted(set(raw.split(b"\0")) - {b""})]


def credential_types(content: bytes) -> list[str]:
    found = []
    for kind, pattern in SECRET_PATTERNS.items():
        for match in pattern.finditer(content):
            value = next((group for group in match.groups() if group is not None), match[0])
            if value.lower() not in PLACEHOLDERS[kind]:
                found.append(kind.decode())
                break
    return found


def verify_export(stage: Path) -> tuple[int, int]:
    count = size = 0
    issues = []
    for file in sorted(stage.rglob("*")):
        if not file.is_file():
            continue
        relative = PurePosixPath(file.relative_to(stage).as_posix())
        if excluded(relative):
            issues.append(f"{relative}: excluded path")
            continue
        content = file.read_bytes()
        count += 1
        size += len(content)
        issues.extend(f"{relative}: possible {kind} credential" for kind in credential_types(content))
    if issues:
        raise ValueError("Safety check failed:\n" + "\n".join(issues))
    return count, size


def check_destination(out: Path, root: Path):
    if out == root or root in out.parents or out in root.parents:
        raise ValueError("The destination must be outside the repository and cannot contain it.")
    if out.is_symlink():
        raise ValueError("The destination must not be a symbolic link.")
    if not out.exists():
        return
    marker = out / MARKER
    repository = out / ".git"
    if (not out.is_dir() or marker.is_symlink() or not marker.is_file()
            or marker.read_bytes() != MARKER_CONTENT or repository.exists() or repository.is_symlink()):
        raise ValueError("The destination exists and is not a replaceable MemeGraph export.")


def export(root: Path, out: Path) -> tuple[int, int]:
    root = root.resolve()
    # Resolve parent aliases, but preserve the final component for symlink checks.
    if out.is_symlink():
        raise ValueError("The destination must not be a symbolic link.")
    out = out.parent.resolve() / out.name
    check_destination(out, root)
    paths = [path for path in tracked_paths(root) if not excluded(path)]
    out.parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=".memegraph-export-", dir=out.parent))
    stage = scratch / "new"
    previous = scratch / "previous"
    stage.mkdir()
    try:
        for path in paths:
            source = root / path
            if not source.is_file() or source.resolve() != source:
                raise ValueError(f"Tracked source is missing, non-regular or a symlink: {path}")
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        stats = verify_export(stage)
        (stage / MARKER).write_bytes(MARKER_CONTENT)

        check_destination(out, root)
        if out.exists():
            out.rename(previous)
        try:
            stage.rename(out)
        except OSError:
            if previous.exists() and not out.exists():
                previous.rename(out)
            raise
        if previous.exists():
            shutil.rmtree(previous)
        return stats
    finally:
        if not previous.exists():
            shutil.rmtree(scratch)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT.parent / "MemeGraph-public")
    args = parser.parse_args()
    try:
        count, size = export(ROOT, args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Export failed: {error}")
        return 1
    print(f"Exported {count} tracked files ({size:,} bytes), plus the export marker.")
    print("Images in excluded paths: none; private .env files: none; credential patterns: none.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
