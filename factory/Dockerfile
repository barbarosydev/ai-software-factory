# The factory as a container: the Python application, and the browser checks it runs on each site.
# scripts/factory-image.sh builds it. Every input is pinned; bump with the upgrade-version skill.

FROM ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d AS uv

# Brings Node, Python and Chromium. Its version must equal @playwright/test in ai-factory-websites.
FROM mcr.microsoft.com/playwright:v1.65.1-noble@sha256:1507cbfc550a63a6b7396791ca4f00df17beb56342d2447b3f106c306f525579

COPY --from=uv /uv /usr/local/bin/uv

# The checks change rarely and the application often, so the checks come first.
ADD https://github.com/barbarosydev/ai-factory-websites.git#3ab0487cadbbf9ba9679349c997b97ab59fc319b /websites
RUN npm ci --prefix /websites --ignore-scripts --no-audit --no-fund \
    && npm cache clean --force

ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY src ./src
RUN uv sync --locked --no-dev --no-editable --no-cache

ENV PATH="/app/.venv/bin:$PATH" \
    HOME=/tmp \
    PYTHONUNBUFFERED=1 \
    PYDANTIC_AI_NO_BANNER=1 \
    PYDANTIC_AI_NO_VERSION_CHECK=1 \
    FACTORY_WEBSITES_REPO=/websites \
    FACTORY_BUILDS_DIR=/builds

# pwuser of the base image, as a number so that Kubernetes can see it is not root.
USER 1001:1001
# Python turns SIGINT into a clean stop: the worker hands its task back to Temporal.
STOPSIGNAL SIGINT
CMD ["python", "-m", "factory.cli", "run"]
