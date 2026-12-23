+++
title = "CI action fixes: GitHub API errors, transport errors, url output, bad numeric input"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "discarded"
closed_at = 2026-12-23
+++

Found while checking the specs against the code. Capability: `deploy/ci-action`. The behaviour below is not promised by the specs until fixed or decided.

- **GHES**: the artifact URL is built from `GITHUB_API_URL` and the run URL is empty off github.com, while the host's artifact prefix defaults to api.github.com; see [[046]].
- **Teardown never marks the preview's GitHub environment inactive**: decide whether it should.

The API and transport errors, the numeric inputs and the `ignored` abort moved to [[066]]. Related: [[043]].

The `url` output moved to [[071]].

## Comments

### 2026-12-23T09:41:29Z

Its two remaining bullets (GHES and the inactive preview environment) were merged into [[046]]; nothing is left here.
