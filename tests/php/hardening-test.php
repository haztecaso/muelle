<?php
// Runs nix/modules/wordpress/mu-plugins/hardening.php against a stub of the
// WordPress hooks it uses: php hardening-test.php <path to hardening.php>
// There is no WordPress here, so this checks what the plugin decides, not
// that WordPress calls it (the VM test covers loading).

$filters = [];
$actions = [];
$logged_in = false;
$calls = [];

function add_filter($name, $fn, $priority = 10, $args = 1) { global $filters; $filters[$name][] = $fn; }
function add_action($name, $fn, $priority = 10, $args = 1) { global $actions; $actions[$name][] = $fn; }
function is_user_logged_in() { global $logged_in; return $logged_in; }
function status_header($code) { global $calls; $calls[] = "status_header:$code"; }
function nocache_headers() { global $calls; $calls[] = 'nocache_headers'; }
class Stub_Query { function set_404() { global $calls; $calls[] = 'set_404'; } }
$wp_query = new Stub_Query();

require $argv[1];

$failures = [];
function check($ok, $what) { global $failures; if (!$ok) { $failures[] = $what; } }

$routes = [
	'/wp/v2/users' => 1, '/wp/v2/users/(?P<id>[\d]+)' => 1, '/wp/v2/users/me' => 1,
	'/wp/v2/posts' => 1, '/wp/v2/usersettings' => 1, '/oembed/1.0/embed' => 1,
];

// anonymous: users routes are gone, the others stay
$left = array_keys($filters['rest_endpoints'][0]($routes));
check($left === ['/wp/v2/posts', '/wp/v2/usersettings', '/oembed/1.0/embed'], 'anonymous REST routes: ' . implode(',', $left));

// logged in: nothing is touched
$logged_in = true;
check($filters['rest_endpoints'][0]($routes) === $routes, 'logged-in REST routes changed');

// ?author=N
$logged_in = false;
$_GET = ['author' => '1'];
$calls = [];
$actions['template_redirect'][0]();
check($calls === ['set_404', 'status_header:404', 'nocache_headers'], 'anonymous ?author=1: ' . implode(',', $calls));

$logged_in = true;
$calls = [];
$actions['template_redirect'][0]();
check($calls === [], 'logged-in ?author=1 was answered 404');

$logged_in = false;
$_GET = ['p' => '3'];
$calls = [];
$actions['template_redirect'][0]();
check($calls === [], 'a request without author was answered 404');

// sitemap of authors
$provider = new stdClass();
check($filters['wp_sitemaps_add_provider'][0]($provider, 'users') === false, 'users sitemap provider kept');
check($filters['wp_sitemaps_add_provider'][0]($provider, 'posts') === $provider, 'posts sitemap provider dropped');

if ($failures) {
	fwrite(STDERR, "FAILED:\n  " . implode("\n  ", $failures) . "\n");
	exit(1);
}
echo "hardening.php: ok\n";
