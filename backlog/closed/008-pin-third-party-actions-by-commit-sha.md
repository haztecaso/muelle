+++
title = "Pin third-party actions by commit SHA"
type = "task"
origin = "manual"
created = 2026-11-04
labels = [
    "dependencies",
    "github-actions",
]
github = 18
prs = [
    26,
]
closed = "implemented"
closed_at = 2026-11-04
+++

Third-party actions are referenced by tag, which their owners (or an attacker who compromises them) can move.

The one that matters most is in `action.yml`:

```yaml
- uses: actions/setup-python@v7
```

It runs inside every consumer's deploy job, in the same job as the `MUELLE_SECRET` and the `GITHUB_TOKEN` passed to the client, so a moved tag could exfiltrate both. The README already asks consumers to pin muelle itself by SHA; muelle should do the same for what it pulls in.

Also tag-pinned: `actions/checkout`, `cachix/install-nix-action`, `astral-sh/setup-uv` in `ci.yml` / `release.yml` / `flake-update.yml`.

## Proposal

- Pin every `uses:` to a full commit SHA with the version as a comment (`uses: actions/setup-python@<sha> # v7.x.y`).
- Dependabot (`github-actions` ecosystem, already configured) updates SHA pins and keeps the comment in sync.
- Optionally enforce it in CI (e.g. a `zizmor` or `actionlint` + grep check for non-SHA `uses:`).
