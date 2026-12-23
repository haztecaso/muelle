# nginx vhost of each WordPress site, at <domain> and rooted at <root>:
# PHP through the site's php-fpm pool, deny rules, static asset expiry,
# WebP/AVIF serving for the Converter for Media plugin and, with
# `caching.enable`, a FastCGI page cache purged from the host itself.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.services.muelle;
  headers = import ../headers.nix lib;

  vhost = s: {
    upstreams."php-${s.appName}".servers."unix:${config.services.phpfpm.pools.${s.appName}.socket}" =
      { };
    additionalModules = lib.optional s.caching.enable pkgs.nginxModules.cache-purge ++ [
      pkgs.nginxModules.brotli
    ];
    appendHttpConfig = lib.optionalString s.caching.enable ''
      fastcgi_cache_path /var/cache/nginx/${s.appName}
        levels=1:2
        keys_zone=${s.appName}:100m
        max_size=1g
        inactive=${s.caching.time}
        use_temp_path=off;
    '';
    virtualHosts.${s.domain} = {
      inherit (s) root;
      useACMEHost = s.acmeHost;
      forceSSL = true;
      extraConfig = ''
        index index.php index.html;
        error_log ${s.errorLogFile} warn;
        access_log ${s.accessLogFile};
        client_max_body_size ${toString s.maxUploadMB}M;
        gzip on;
        gzip_vary on;
        gzip_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;
        brotli on;
        brotli_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;

        # Converter for Media plugin (WebP/AVIF serving)
        set $ext_avif ".avif";
        if ($http_accept !~* "image/avif") {
            set $ext_avif "";
        }

        set $ext_webp ".webp";
        if ($http_accept !~* "image/webp") {
            set $ext_webp "";
        }
        ${lib.optionalString s.caching.enable ''
          set $skip_cache 0;
          if ($request_method = POST) { set $skip_cache 1; }
          if ($query_string != "") { set $skip_cache 1; }
          if ($request_uri ~* "/wp-admin/|/xmlrpc\.php|wp-.*\.php|/feed/|index\.php|sitemap(_index)?\.xml") {
            set $skip_cache 1;
          }
          if ($http_cookie ~* "comment_author|wordpress_[a-f0-9]+|wp-postpass|wordpress_no_cache|wordpress_logged_in") {
            set $skip_cache 1;
          }
          add_header X-FastCGI-Cache $upstream_cache_status;
        ''}
      ''
      + headers.render s.headers;
      locations = {
        "/".extraConfig = ''
          try_files $uri $uri/ /index.php?$args;
        '';
        "~ \\.php$".extraConfig = ''
          fastcgi_split_path_info ^(.+\.php)(/.+)$;
          fastcgi_intercept_errors on;
          fastcgi_pass php-${s.appName};
          include ${pkgs.nginx}/conf/fastcgi_params;
          include ${pkgs.nginx}/conf/fastcgi.conf;
          fastcgi_param  SCRIPT_FILENAME $document_root$fastcgi_script_name;
          ${lib.optionalString s.caching.enable ''
            fastcgi_cache ${s.appName};
            fastcgi_cache_key "$scheme$host$request_uri";
            fastcgi_cache_valid ${cacheStatus s} ${s.caching.time};
            fastcgi_cache_bypass $skip_cache;
            fastcgi_no_cache $skip_cache;
            fastcgi_ignore_headers Cache-Control Expires;
          ''}
        '';
        # nginx tries regex locations in order, and NixOS sorts them by
        # priority, then name: the deny rules must come before the PHP one
        "~* /(wp-config\\.php|readme\\.html|license\\.txt)" = {
          priority = 900;
          extraConfig = ''
            deny all;
          '';
        };
        # PHP where WordPress writes is never run; plugins and themes keep
        # their entry points
        "~* /(?:uploads|files|cache|upgrade)/.*\\.php$" = {
          priority = 900;
          extraConfig = ''
            deny all;
          '';
        };
        # core includes are never requested directly, except the TinyMCE loader
        "~* ^/wp-includes/(?!js/tinymce/wp-tinymce\\.php$).*\\.php$" = {
          priority = 900;
          extraConfig = ''
            deny all;
          '';
        };
        "~* ^.+\\.(bak|log|old|orig|original|php#|php~|php_bak|save|swo|swp|sql)$" = {
          priority = 900;
          extraConfig = ''
            deny all;
            access_log off;
            log_not_found off;
          '';
        };
        "/favicon.ico".extraConfig = ''
          log_not_found off;
          access_log off;
        '';
        "/robots.txt".extraConfig = ''
          allow all;
          log_not_found off;
          access_log off;
        '';
        # static assets
        "~* \\.(js|css|ico|avif|svg|woff2?)$".extraConfig = ''
          expires max;
          log_not_found off;
        '';
        # Converter for Media plugin: WebP/AVIF from uploads-webpc/, else the original
        # (add_header here hides the server-level ones: the site's are repeated)
        "~* ^/wp-content/(?<path>.+)\\.(?<ext>jpe?g|png|gif|webp)$".extraConfig = ''
          add_header Vary Accept;
          expires 365d;
          try_files
            /wp-content/uploads-webpc/$path.$ext$ext_avif
            /wp-content/uploads-webpc/$path.$ext$ext_webp
            $uri =404;
        ''
        + headers.render s.headers;
      }
      // lib.optionalAttrs s.caching.enable {
        "~ ^/purge(/.*)".extraConfig = purge s ''"$scheme$host$1"'';
        "/purgeall".extraConfig = purge s ''"*"'';
      };
    };
  };

  # 200, plus 301 and 302 unless excluded
  cacheStatus = s: "200" + lib.optionalString (!s.caching.excludeRedirects) " 301 302";

  # purging is allowed from the host itself only (loopback or its own address)
  purge = s: key: ''
    set $allow_purge 0;
    if ($remote_addr = 127.0.0.1) { set $allow_purge 1; }
    if ($remote_addr = "::1") { set $allow_purge 1; }
    if ($remote_addr = $server_addr) { set $allow_purge 1; }
    if ($allow_purge = 0) { return 403; }
    fastcgi_cache_purge ${s.appName} ${key};
  '';
in
{
  config = lib.mkIf cfg.enable {
    services.nginx = lib.mkMerge (lib.mapAttrsToList (_: vhost) cfg.wordpress.sites);
  };
}
