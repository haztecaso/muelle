+++
title = "Allow tag patterns in prodBranches"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 36
+++

Sites that deploy prod from `v*` tags (for example `site-a.test`) send the tag name as `branch` (`GITHUB_REF_NAME`, e.g. `v1.2.3`). `prodBranches` (PR #28) only takes exact names, so those sites have to set `prodBranches = null` and lose the guard.

Proposal: accept patterns in `prodBranches` (e.g. glob `v*`, or a separate `prodTags` option), checked in `receive.validate`. Possibly send `ref_type` (branch/tag) in the payload so a branch named `v1` cannot pass as a tag; that would be an additive field, validated when present.
