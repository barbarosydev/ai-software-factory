"""Puts the texts of the developer agent into the page template.

The template owns all of the HTML, so that it is the same on each site and always valid.
Jinja2 escapes the texts.
"""

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from factory.contracts import SiteContent, WebsiteSpecification
from factory.sites.color import readable_palette

_environment = Environment(
    loader=PackageLoader("factory", "sites/template"),
    autoescape=select_autoescape(["html.j2"]),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
FILES = ("index.html.j2", "styles.css.j2", "script.js")


def render_site(spec: WebsiteSpecification, content: SiteContent) -> dict[str, str]:
    """Return the files of a site by name. The content must have every section of the spec."""
    palette = readable_palette(spec.theme)
    return {
        name.removesuffix(".j2"): _environment.get_template(name).render(
            spec=spec, content=content, palette=palette
        )
        for name in FILES
    }
