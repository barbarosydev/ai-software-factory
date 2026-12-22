# 0001. One repo for agents and platform, one for websites

Accepted, 2026-12-22

## Context

The first version used three repos: a Go and Python factory, its infrastructure, and the websites. Most changes to the factory needed matching changes to the infrastructure, and each repo carried its own copy of the scripts, hooks, policies and CI.

GitHub gives an App write access to a whole repo, never to one folder.

## Decision

- Agents and platform live together here.
- Generated websites stay in `ai-factory-websites`, with the browser checks that judge them.
- The factory's GitHub App is installed only on the websites repo.
- This repo starts with a new history. Tested parts are copied in; the rest is rewritten.

## Consequences

- One pull request can change an agent and the platform it needs.
- The bot has no access to the factory's own code, with no extra rules to maintain.
- A change to a browser check that an agent depends on still needs two pull requests.
- History before this date is in the old repos.
