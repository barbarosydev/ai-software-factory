# 0007. How the factory works on GitHub issues

Accepted, 2026-12-22

## Context

Customers ask for websites in the issues of `ai-factory-websites`. The first version kept a workflow open while it waited for an answer, sent it signals from a poller, and used git worktrees, a push helper for credentials and an own implementation of the GitHub App login.

## Decision

- **The label is the state.** `factory:ready`, `running`, `waiting`, `review`, `failed` or `rejected` says where a request stands. The factory keeps no list of its own, so there is nothing to get out of step.
- **One workflow is one turn.** `HandleIssue` reads the issue, runs `BuildSite` as a child workflow and ends with a pull request, a question, a rejection or an error on the issue. A rejection closes the issue: the factory does not build this, or the site to change does not exist. It never waits for a person. An answer to a question makes the issue due again, and the next workflow reads the whole issue with all replies.
- **The factory polls every 30 seconds.** GitHub cannot reach a laptop without a tunnel. The workflow id `issue-<number>` makes sure that an issue is worked on only once at a time.
- **Commits go through GitHub's API.** The factory uploads the files of the checked site and puts them in place of the folder on top of the newest `main`. No checkout, no git, no push credentials, and never an outdated copy.
- **A change is a list of edits.** Each site has its texts in `content.json`, next to `spec.json`. The editor agent names the texts to replace and the texts to add, and code applies that. A text it does not mention cannot change. The pull request lists every text that was changed or removed. Before, the model wrote the changed page or section again. In tests on the Mac it then dropped texts, shortened an address and lost a phone number. The editor uses the larger model of the PM agent, because `gemma4:e4b` left out parts of a request.
- **Code decides which folder is written.** The PM agent proposes a name for a new site. It cannot take the folder of another site or move a change to a different one.
- **A GitHub App, limited to one repo.** `githubkit` signs in with the private key from the macOS Keychain, which reaches it as a [Kubernetes Secret](0008-factory-in-the-cluster.md). The App can write to `ai-factory-websites` and nothing else, and it never merges.
- **Only known people count.** The websites repo is public. Issues and replies from anybody outside `FACTORY_GITHUB_REQUESTERS` are ignored.

## Consequences

- A person merges every site. There is no automatic mode as in the first version.
- `factory:done` is not used any more: merging the pull request closes the issue.
- A site without `content.json` cannot be changed. The model can still choose a wrong text to replace; the list in the pull request shows it.
- Only the first 100 comments of an issue are read.
