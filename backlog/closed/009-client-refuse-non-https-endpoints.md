+++
title = "Client: refuse non-https endpoints"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 19
prs = [
    23,
]
closed = "implemented"
closed_at = 2026-11-04
+++

`muelle-client` accepts any `MUELLE_ENDPOINT` scheme. Over `http://` the request body travels in cleartext, including the `GITHUB_TOKEN` used for the artifact download (the HMAC signature authenticates the body, it does not hide it). Anyone on the path can read the token and use it while the job is still running.

## Proposal

- In `settings_from_env`, reject endpoints that are not `https://`, except loopback hosts (`127.0.0.1`, `::1`, `localhost`) so the CI check against `http://127.0.0.1:9` and local testing keep working.
- Optional escape hatch (`MUELLE_ALLOW_INSECURE=true`) for private networks, if anyone needs it.
- Unit test for both cases.

## Related

Failure messages on the public `/status/<id>` endpoint ([[011]]) are a similar minor hardening item.
