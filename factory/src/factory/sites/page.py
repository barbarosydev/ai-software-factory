"""Puts the content of the developer agent into the page template.

The template owns everything that is the same on each site and easy to get wrong: the document
head, header, menu, headings, footer, colors, base styles and the menu script.
"""

from jinja2 import Environment, PackageLoader, StrictUndefined

from factory.contracts import SiteContent, WebsiteSpecification
from factory.sites.color import readable_palette

_environment = Environment(
    loader=PackageLoader("factory", "sites/template"),
    autoescape=lambda name: name == "index.html.j2",
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
# Loaded with the module, because a workflow can render a template but not read a file.
_TEMPLATES = {
    "index.html": _environment.get_template("index.html.j2"),
    "styles.css": _environment.get_template("styles.css.j2"),
    "script.js": _environment.get_template("script.js"),
}


def render_site(spec: WebsiteSpecification, content: SiteContent) -> dict[str, str]:
    """Return the files of a site by name. The content must have every section of the spec."""
    values = {
        "spec": spec,
        "content": content,
        "html": {section.id: section.html for section in content.sections},
        "palette": readable_palette(spec.theme),
    }
    return {name: template.render(values) for name, template in _TEMPLATES.items()}
