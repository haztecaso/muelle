+++
name = "<!-- change name -->"
description = "<!-- one sentence -->"
created_at = "<!-- YYYY-MM-DDTHH:MM:SSZ -->"
backlog = [] # numbers of the backlog items this change resolves, e.g. [7, 12]

[created_by]
tool = "<!-- e.g. Claude Code -->"

[created_by.model]
name = "<!-- e.g. Claude Opus -->"
version = "<!-- e.g. 4.6 -->"
reasoning_effort = "<!-- low | medium | high -->"
+++

# <!-- Plan title -->

## Goal

<!-- 1-3 sentences: what gets built and why it matters -->

## Decisions

- <!-- choice or assumption (instead of <discarded alternative>, when not obvious) -->
- Out of scope: <!-- what this change does not do -->

## Phases

### Phase 1: <!-- vertical slice -->

<!-- What this phase delivers -->

**Contracts**

```<!-- project language -->
<!-- Contract type, as a comment -->
<!-- signature -->
```

**Tests**

- `<!-- test suite -->`: <!-- behaviours it covers -->

- [ ] <!-- task -->
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

## Next step

Run `/openspec-apply-change` to implement the first phase.
