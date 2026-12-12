<?php
/**
 * Plugin Name: Muelle hardening
 * Description: Hide user enumeration vectors from anonymous visitors. Managed by muelle; do not edit.
 */

// REST: /wp/v2/users (and /users/N) only exist for logged-in users.
add_filter('rest_endpoints', function ($endpoints) {
	if (is_user_logged_in()) {
		return $endpoints;
	}
	foreach (array_keys($endpoints) as $route) {
		if (preg_match('#^/wp/v2/users(/|$)#', $route)) {
			unset($endpoints[$route]);
		}
	}
	return $endpoints;
});

// ?author=N would redirect to /author/<login>/ and leak the login.
add_action('template_redirect', function () {
	if (!is_user_logged_in() && isset($_GET['author'])) {
		global $wp_query;
		$wp_query->set_404();
		status_header(404);
		nocache_headers();
	}
}, 0);

// core sitemap of authors lists their slugs.
add_filter('wp_sitemaps_add_provider', function ($provider, $name) {
	return $name === 'users' ? false : $provider;
}, 10, 2);
