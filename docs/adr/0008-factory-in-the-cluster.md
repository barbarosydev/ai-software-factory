# 0008. The factory runs in the cluster

Accepted, 2026-12-23

## Context

`task run` worked on issues from a terminal on the Mac. It stopped when the terminal closed, read the key of the GitHub App itself, and could not move to a cloud cluster.

## Decision

- **One Deployment, one pod.** The Terraform module `factory` runs `python -m factory.cli run`: it polls for issues and is the Temporal worker. A second pod would only wait, because the models answer one request at a time. `task run` is gone, so there is only one way to work on issues.
- **One image with the browser checks inside.** The image starts from Playwright's, which brings Node, Python and Chromium. The checks come from a pinned commit of `ai-factory-websites`, so a pod needs no checkout. A new version of the checks means a new commit in `factory/Dockerfile`.
- **The tag is a hash of the files.** `scripts/factory-image.sh` builds the image and imports it into k3d. A change gives a new name, so `task plan` shows it and Terraform replaces the pod. Without a registry there is no digest to pin; the module accepts this tag or a digest, and nothing else.
- **As few rights as possible.** The pod runs without root, without capabilities, with a read-only file system and without a token for the Kubernetes API. Nothing can connect to it. It can reach LiteLLM, Temporal, Phoenix and HTTPS addresses outside the cluster.
- **The key takes one way.** `scripts/terraform.sh` reads the private key from the Keychain into an ephemeral variable, and Terraform writes it to a write-only Secret. It is never in the state or in a plan.
- **The factory is optional.** Without a GitHub App on the Mac the platform is installed without it, and `task build` still works.
- **A volume for the builds.** The browser checks write the site and its screenshots, and the pull request reads them in a later activity. The volume keeps them when the pod is replaced in between.
- **A local build has its own queue.** `task build` and `task eval` write to the disk of the Mac. Each uses a Temporal task queue of its own, so the pod never takes a part of their work.

## Consequences

- The factory works on issues whenever the cluster runs. `task down` stops it; Temporal continues an open workflow after the next `task up`.
- `task build` next to a running issue makes Ollama switch between models, and both get slower.
- The image is about 1 GB compressed, 4 GB on disk, most of it browsers.
- For AKS the image goes to a registry, and its digest replaces the tag.
