## MODIFIED Requirements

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

## ADDED Requirements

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
