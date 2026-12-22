"""The file jail: an agent can read and write one site folder and nothing else."""

import pathlib

from factory.contracts import validate_site_slug

MAX_READ_BYTES = 64 * 1024
MAX_WRITE_BYTES = 512 * 1024
ALLOWED_EXTENSIONS = {".html", ".css", ".js", ".svg", ".json"}


def sanitize_rel_path(raw: str) -> str:
    """Validate a relative path inside a site directory, blocking traversal and dotfiles."""
    p = raw.strip().replace("\\", "/").removeprefix("./")
    if not p or p == ".":
        raise ValueError("path must not be empty")
    if p.startswith("/") or pathlib.PurePosixPath(p).is_absolute():
        raise ValueError(f"absolute paths are forbidden: {raw!r}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    if not parts:
        raise ValueError("path must not be empty")
    for seg in parts:
        if seg == ".." or seg.startswith("."):
            raise ValueError(f"hidden or traversal path segment forbidden in {raw!r}")
    return "/".join(parts)


class SiteSandbox:
    """Confines Developer Agent filesystem operations strictly to sites/<slug>/."""

    def __init__(self, site_dir: str | pathlib.Path) -> None:
        requested_root = pathlib.Path(site_dir).absolute()
        if requested_root.is_symlink() or requested_root.parent.is_symlink():
            raise ValueError(f"symlinked site sandbox root is forbidden: {requested_root}")
        requested_root.mkdir(parents=True, exist_ok=True)
        self.root_real = requested_root.resolve()
        self.root_path = self.root_real

    def _resolve_safe(self, rel: str) -> pathlib.Path:
        clean = sanitize_rel_path(rel)
        target = self.root_path / clean
        cur = self.root_path
        for part in pathlib.PurePosixPath(clean).parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f"symlinks are forbidden inside sandbox: {clean!r}")
        resolved = target.resolve()
        if resolved != self.root_real and self.root_real not in resolved.parents:
            raise ValueError(f"path escapes sandbox root: {clean!r}")
        return target

    def list_files(self) -> list[str]:
        files: list[str] = []
        for path in sorted(self.root_path.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(self.root_path).as_posix()
            if any(seg.startswith(".") for seg in rel.split("/")):
                continue
            files.append(rel)
        return files

    def read_file(self, rel: str) -> str:
        target = self._resolve_safe(rel)
        if not target.is_file():
            raise FileNotFoundError(f"file {rel!r} does not exist")
        data = target.read_bytes()
        if len(data) > MAX_READ_BYTES:
            raise ValueError(f"file {rel!r} exceeds {MAX_READ_BYTES} bytes")
        return data.decode("utf-8")

    def write_file(self, rel: str, content: str) -> int:
        clean = sanitize_rel_path(rel)
        ext = pathlib.PurePosixPath(clean).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(
                f"file extension {ext!r} is not allowed (allowed: {sorted(ALLOWED_EXTENSIONS)})"
            )
        encoded = content.encode("utf-8")
        if len(encoded) > MAX_WRITE_BYTES:
            raise ValueError(f"content exceeds max size of {MAX_WRITE_BYTES} bytes")
        target = self._resolve_safe(clean)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encoded)
        return len(encoded)


def site_dir_for_worktree(worktree_dir: str, slug: str) -> pathlib.Path:
    validate_site_slug(slug)
    worktree = pathlib.Path(worktree_dir).resolve()
    sites_dir = worktree / "sites"
    site_dir = sites_dir / slug
    if sites_dir.is_symlink() or site_dir.is_symlink():
        raise ValueError(f"symlinked site path is forbidden: {site_dir}")
    return site_dir
