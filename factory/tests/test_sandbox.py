"""Tests for the file jail: no path may leave the site folder."""

import pathlib

import pytest

from factory.sites.sandbox import MAX_READ_BYTES, SiteSandbox, site_dir_for_worktree


def test_site_sandbox_blocks_escapes_symlinks_and_bad_extensions(tmp_path: pathlib.Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    site_dir = tmp_path / "sites" / "kaffeekultur-berlin"
    sb = SiteSandbox(site_dir)
    (site_dir / "escape.html").symlink_to(secret)

    for bad in (
        "../../secret.txt",
        "../secret.txt",
        "/etc/passwd",
        ".git/config",
        ".env",
        "escape.html",
    ):
        with pytest.raises((ValueError, OSError)):
            sb.read_file(bad)
        with pytest.raises((ValueError, OSError)):
            sb.write_file(bad, "pwned")

    for bad_ext in ("run.sh", "payload.py", "bin.exe"):
        with pytest.raises(ValueError):
            sb.write_file(bad_ext, "echo hi")

    sb.write_file("index.html", "<h1>Valid</h1>")
    assert sb.read_file("index.html") == "<h1>Valid</h1>"


def test_site_sandbox_rejects_symlinked_site_root(tmp_path: pathlib.Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    sites = tmp_path / "wt" / "sites"
    sites.mkdir(parents=True)
    (sites / "kaffeekultur-berlin").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError, match="symlink"):
        site_dir_for_worktree(str(tmp_path / "wt"), "kaffeekultur-berlin")

    with pytest.raises(ValueError, match="symlink"):
        SiteSandbox(sites / "kaffeekultur-berlin")


def test_read_file_returns_whole_pages_and_refuses_to_cut_large_ones(
    tmp_path: pathlib.Path,
) -> None:
    sb = SiteSandbox(tmp_path / "site")
    page = "x" * 20_000
    sb.write_file("index.html", page)
    assert sb.read_file("index.html") == page

    sb.write_file("big.html", "x" * (MAX_READ_BYTES + 1))
    with pytest.raises(ValueError, match="exceeds"):
        sb.read_file("big.html")
