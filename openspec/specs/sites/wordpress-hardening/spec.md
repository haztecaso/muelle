# wordpress-hardening Specification

## Purpose

How a WordPress site is hardened against visitors, against plugins and against the other sites on the same host, and which of those protections the operator can turn off.

## Requirements

### Requirement: Sensitive files and PHP in uploads are denied
The system SHALL answer 403 for `wp-config.php`, `readme.html` and `license.txt`, for PHP files in the directories WordPress writes to (`uploads`, `files`, `cache`, `upgrade`) and in `wp-includes` (except `wp-includes/js/tinymce/wp-tinymce.php`), and for backup and temporary file names (`.bak`, `.log`, `.old`, `.orig`, `.save`, `.swp`, `.sql` and similar). PHP files of plugins and themes are served.

#### Scenario: PHP in uploads
- **GIVEN** a file `wp-content/uploads/x.php`
- **WHEN** a visitor requests it
- **THEN** the answer is 403 and the file is not run

#### Scenario: Configuration file
- **GIVEN** a site with `wp-config.php`
- **WHEN** a visitor requests `/wp-config.php`
- **THEN** the answer is 403

#### Scenario: Plugin entry point
- **GIVEN** a plugin with a PHP file `wp-content/plugins/form.test/submit.php`
- **WHEN** a visitor requests it
- **THEN** the file is run through PHP

#### Scenario: Core include
- **GIVEN** the file `wp-includes/version.php`
- **WHEN** a visitor requests it
- **THEN** the answer is 403

### Requirement: Sites are isolated from each other
The system SHALL, unless the site sets `hardening.isolation.enable = false` (default true), restrict the site's PHP to the site's `root`, `/tmp` and `/nix/store` (plus the paths in `hardening.isolation.openBasedir`) and hide the roots of the other sites from the pool's unit, except roots that contain or lie inside its own.

#### Scenario: PHP reads outside the root
- **GIVEN** a site with isolation enabled
- **WHEN** its PHP reads a file outside its `root`
- **THEN** the access is blocked

#### Scenario: Another site's root
- **GIVEN** two sites with separate roots
- **WHEN** a program started by one site's PHP lists the other's root
- **THEN** it is not visible

#### Scenario: Isolation off
- **GIVEN** a site with `hardening.isolation.enable = false`
- **WHEN** the host configuration is evaluated
- **THEN** PHP is not restricted for that site and the other roots remain visible to its pool

### Requirement: Dangerous PHP functions can be disabled
The system SHALL disable the PHP functions the operator lists in `hardening.isolation.disableFunctions` for that site's pool when isolation is on, and none by default.

#### Scenario: Disabling exec
- **GIVEN** the operator sets `disableFunctions = [ "exec" "system" ]` on a site with isolation on
- **WHEN** the host configuration is evaluated
- **THEN** the pool disables those functions

### Requirement: Some user enumeration routes are closed by default
The system SHALL, when `hardening.hideUsers` is on (default true), close the REST users routes, `?author=N` lookups and the sitemap of authors to visitors who are not logged in, without affecting logged-in users. Other places that name authors are not covered.

#### Scenario: Anonymous visitor
- **GIVEN** `hideUsers` is on
- **WHEN** an anonymous visitor requests `/wp-json/wp/v2/users` or `/?author=1`
- **THEN** no user is revealed (the route is missing, the lookup answers 404)

### Requirement: The plugin and theme editors are off by default
The system SHALL, when `hardening.disableFileEdit` is on (default true), define `DISALLOW_FILE_EDIT` for the site, unless `wp-config.php` defines it itself, leaving plugin and theme installation from wp-admin working.

#### Scenario: Default site
- **GIVEN** a site with the defaults
- **WHEN** wp-cli evaluates WordPress as the site's user
- **THEN** `DISALLOW_FILE_EDIT` is defined and `DISALLOW_FILE_MODS` is not

### Requirement: Installing and updating from wp-admin can be forbidden
The system SHALL, when `hardening.disableFileMods` is on (default false), define `DISALLOW_FILE_MODS` for the site, unless `wp-config.php` defines it itself, which also forbids WordPress's own automatic updates.

#### Scenario: Enabled
- **GIVEN** the operator sets `disableFileMods = true`
- **WHEN** wp-cli evaluates WordPress as the site's user
- **THEN** `DISALLOW_FILE_MODS` is defined

### Requirement: Managed must-use plugins are linked, updated and removed with the options
The system SHALL link the plugins it manages (users, file edits and mods, image sizes) into `wp-content/mu-plugins` of each site from the host's read-only store, when the host boots, every hour, when the options that decide them change and when its unit is restarted, and remove the ones it linked when their option no longer asks for them, never touching other files, and doing nothing when `wp-content` does not exist.

#### Scenario: Option changes
- **GIVEN** a site that had `imageSizes.disable` set
- **WHEN** the operator empties it and activates
- **THEN** the link to that plugin is removed and plugins the operator installed there remain

#### Scenario: Page cache after a change
- **GIVEN** a site with `caching.enable` on
- **WHEN** the linked plugins change
- **THEN** the page cache of the site is emptied

#### Scenario: Deleted link
- **GIVEN** a site whose managed link in `mu-plugins` was deleted
- **WHEN** an hour passes
- **THEN** the link is back

#### Scenario: WordPress installed later
- **GIVEN** a site whose `wp-content` did not exist when the host booted
- **WHEN** the operator installs WordPress and an hour passes
- **THEN** the managed plugins are linked, with no reboot or restart

### Requirement: wp-config.php is private to the site's user
The system SHALL set `wp-config.php` in the site's `root` to mode 0600 at boot, whenever its unit changes and daily, running as the site's user, and SHALL fail visibly when the file does not belong to the site's user or is a symbolic link, doing nothing when it does not exist.

#### Scenario: Loose mode corrected
- **GIVEN** a `wp-config.php` of the site's user with mode 0666
- **WHEN** the unit runs
- **THEN** the mode becomes 0600

#### Scenario: Foreign owner or symbolic link
- **GIVEN** a `wp-config.php` owned by another user or a symbolic link
- **WHEN** the unit runs
- **THEN** it fails and the file is not changed

#### Scenario: No wp-config.php
- **GIVEN** a site root without `wp-config.php`
- **WHEN** the unit runs
- **THEN** it succeeds and changes nothing

### Requirement: Managed must-use plugins are linked as the site's user
The system SHALL make and remove the links of the managed must-use plugins as the site's user, so a symbolic link planted by the site in place of `wp-content` or `mu-plugins` cannot make it act outside the site's own files, and SHALL fail visibly when `wp-content` is not writable by the site's user. The system assumes that `wp-content` belongs to the site's user. Emptying the page cache stays a step of the host, not of the site's user.

#### Scenario: Planted symbolic link
- **GIVEN** `wp-content/mu-plugins` is a symbolic link to a directory the site's user cannot write
- **WHEN** the unit runs
- **THEN** it fails and nothing outside the site's files changes

#### Scenario: Directory not writable
- **GIVEN** a `wp-content` that the site's user cannot write
- **WHEN** the unit runs
- **THEN** it fails and the answer names the directory
