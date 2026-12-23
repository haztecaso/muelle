## Added

### Preview user
The unprivileged system user that the services of one running backup preview run as. Each running backup preview has its own, so one backup preview cannot read the files, database or sockets of another.
Avoid: preview account, sandbox user.

## Changed

### Preview lifetime
How long a preview or backup preview lives. A CI preview expires when its last deploy is older than the site's limit; a backup preview has a lifetime set when it is started and moved later by an extension, which never shortens it and never carries it past the maximum counted from its start.
Was: a backup preview had a lifetime set when started or extended, with a maximum, and an extension could shorten it.

### Site helper
A small service of a site that runs a fixed list of actions as the site's own user and answers one request per connection. Only the members of the site helper group (`muelle-site`) can reach it.
Was: only the `muelle` group could reach it.

### Sweep
The periodic removal of backup previews that are expired, whose services are gone, or whose start never finished, and of the leftovers that no record accounts for.
Was: the periodic removal of expired backup previews.
