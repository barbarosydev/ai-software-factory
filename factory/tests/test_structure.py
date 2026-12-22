"""Tests for the static site checks."""

import pathlib

from factory.contracts import SectionSpec, WebsiteSpecification
from factory.sites.sandbox import SiteSandbox
from factory.sites.structure import check_site_structure, scan_external_urls


def _sample_spec() -> WebsiteSpecification:
    return WebsiteSpecification(
        site_slug="kaffeekultur-berlin",
        page_title="Kaffeekultur Berlin",
        sections=[
            SectionSpec(
                id="hero",
                heading="Kaffeekultur Berlin",
                purpose="Welcome visitors with the roastery tagline and primary call to action.",
                required_keywords=["Kreuzberg"],
            ),
            SectionSpec(id="menu", heading="Menu", purpose="Drinks"),
            SectionSpec(id="hours", heading="Hours", purpose="Schedule"),
        ],
    )


def test_check_site_structure_rejects_leaked_purpose_and_external_urls(
    tmp_path: pathlib.Path,
) -> None:
    sb = SiteSandbox(tmp_path / "site")
    sb.write_file(
        "index.html",
        """<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Cafe</title></head>
<body>
  <header><nav><a href="#menu">Menu</a></nav></header>
  <main>
    <section id="hero"><h1>Kaffeekultur Berlin</h1><p>Kreuzberg</p>
      <p>Welcome visitors with the roastery tagline and primary call to action.</p>
    </section>
    <section id="menu"><h2>Menu</h2></section>
    <section id="hours"><h2>Hours</h2></section>
  </main>
  <footer>Cafe</footer>
</body>
</html>""",
    )
    res = check_site_structure(sb, _sample_spec())
    assert not res.passed
    assert any("leaked spec.purpose" in err for err in res.errors)

    sb.write_file("styles.css", 'body { background: url("https://cdn.example/bg.png"); }')
    assert len(scan_external_urls(sb)) == 1


def test_check_site_structure_enforces_charset_and_utf8_footer(tmp_path: pathlib.Path) -> None:
    spec = WebsiteSpecification(
        site_slug="kaffeekultur-berlin",
        page_title="Kaffeekultur Berlin",
        footer_text="© 2026 Kaffeekultur Berlin · Oranienstraße 42, 10999 Berlin-Kreuzberg",
        sections=[
            SectionSpec(
                id="hero", heading="Hero", purpose="Intro", required_keywords=["Kreuzberg"]
            ),
            SectionSpec(id="menu", heading="Menu", purpose="Drinks"),
            SectionSpec(id="hours", heading="Hours", purpose="Times"),
        ],
    )
    sb = SiteSandbox(tmp_path / "site")
    sb.write_file(
        "index.html",
        """<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Kaffeekultur</title></head>
<body>
  <header><nav><a href="#hero">Hero</a></nav></header>
  <main>
    <section id="hero"><h1>Kaffeekultur</h1><p>Kreuzberg</p></section>
    <section id="menu"><h2>Menu</h2></section>
    <section id="hours"><h2>Hours</h2></section>
  </main>
  <footer>© 2026 Kaffeekultur Berlin · Oranienstrañe 42, 10999 Berlin-Kreuzberg</footer>
</body>
</html>""",
    )
    res = check_site_structure(sb, spec)
    assert not res.passed
    assert any("spec.footer_text" in err for err in res.errors)

    sb.write_file(
        "index.html",
        sb.read_file("index.html").replace("Oranienstrañe", "Oranienstraße"),
    )
    sb.write_file("styles.css", "/* wiped */")
    res_wiped = check_site_structure(sb, spec)
    assert not res_wiped.passed
    assert any("too minimal" in err for err in res_wiped.errors)

    sb.write_file(
        "styles.css",
        ":root { --primary: #2C1A12; --bg: #FAF6F0; } "
        "body { margin: 0; color: var(--primary); background: var(--bg); font-family: system-ui; } "
        "header, main, footer { padding: 1.5rem; max-width: 72rem; margin: 0 auto; } "
        "nav a { color: var(--primary); text-decoration: none; }",
    )
    res_ok = check_site_structure(sb, spec)
    assert res_ok.passed, res_ok.errors


def test_check_site_structure_catches_placeholders_dead_links_dup_ids_and_sticky_overflow(
    tmp_path: pathlib.Path,
) -> None:
    sb = SiteSandbox(tmp_path / "site")
    sb.write_file(
        "index.html",
        """<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Kaffeekultur</title></head>
<body>
  <header><h1>Logo</h1><button>Menu</button><nav><a href="#hero">Hero</a><a href="#">Dead</a></nav></header>
  <main>
    <section id="hero"><h1>Kaffeekultur</h1><p>Kreuzberg</p><p>Map location placeholder</p></section>
    <section id="menu"><h2 id="dup">Menu</h2></section>
    <section id="hours"><h2 id="dup">Hours</h2></section>
  </main>
  <footer>Kaffeekultur Berlin</footer>
</body>
</html>""",
    )
    sb.write_file(
        "styles.css",
        "/* Existing styles.css content is preserved */\n"
        ":root { --primary: #2C1A12; --bg: #FAF6F0; }\n"
        "body { overflow-x: hidden; color: var(--primary); background: var(--bg); }\n"
        ".site-header { position: sticky; top: 0; }\n"
        "main { padding: 2rem; max-width: 72rem; margin: 0 auto; }\n",
    )
    res = check_site_structure(sb, _sample_spec())
    assert not res.passed
    joined = "\n".join(res.errors)
    assert "exactly one <h1>" in joined
    assert "duplicate element id" in joined
    assert 'type="button"' in joined
    assert "placeholder copy" in joined
    assert "dead or empty link" in joined
    assert "leaked LLM preservation" in joined
    assert "overflow-x: hidden" in joined
