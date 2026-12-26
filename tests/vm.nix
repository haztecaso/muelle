{ muelleModule }:
{
  name = "muelle";

  nodes.machine =
    { pkgs, ... }:
    {
      imports = [ muelleModule ];

      # ACME never succeeds in the VM; nginx runs on the self-signed fallback certs.
      security.acme = {
        acceptTerms = true;
        defaults.email = "test@example.test";
        defaults.server = "https://127.0.0.1/unreachable";
        defaults.dnsProvider = "cloudflare";
        certs."muelle.test".extraDomainNames = [
          "*.muelle.test"
        ];
        certs."demo.test".extraDomainNames = [ "*.demo.test" ];
        certs."pub.test".extraDomainNames = [ "*.pub.test" ];
        certs."wp.test" = { };
      };
      # MariaDB and php-fpm next to nginx
      virtualisation.memorySize = 2048;
      # the backup subtests keep a handful of archives (borg wants free space beyond them)
      virtualisation.diskSize = 4096;
      # the host picks the MariaDB package (see the host contract)
      services.mysql.package = pkgs.mariadb;
      # WordPress core, unconfigured: enough to run PHP through the pool
      systemd.tmpfiles.rules = [
        "C+ /var/www/wordpress/wp.test - - - - ${pkgs.wordpress}/share/wordpress"
      ];
      users.users.nginx.extraGroups = [ "acme" ];
      # muelle-client (python) resolves and verifies TLS like on a runner
      networking.hosts."127.0.0.1" = [ "muelle.test" ];

      environment.etc."muelle-demo".text = "deadbeef";
      environment.etc."muelle-prodonly".text = "cafebabe";
      environment.etc."muelle-pub".text = "f00dface";
      environment.systemPackages = with pkgs; [
        (callPackage ../package.nix { })
        jq
        openssl
        zip
        curl
        socat
        borgbackup
      ];

      services.nginx = {
        enable = true;
        # like a real host: unknown names must not fall through to the first vhost
        virtualHosts."_" = {
          default = true;
          rejectSSL = true;
          locations."/".return = "444";
        };
        # fake GitHub artifact API
        virtualHosts."artifacts" = {
          listen = [
            {
              addr = "127.0.0.1";
              port = 8080;
            }
          ];
          root = "/srv/artifacts";
        };
        commonHttpConfig = "log_format withHost '$host $request';";
        # extends the prod vhost declared by muelle
        virtualHosts."demo.test".locations."/extra".return = "200 extra";
      };

      services.muelle = {
        enable = true;
        domain = "muelle.test";
        acmeHost = "muelle.test";
        # a dump may outlive the limit of the other helper actions (see "site helper limits")
        siteHelper = {
          timeoutSec = 90;
          dumpTimeoutSec = 120;
        };
        # stand-in for an auth gate on the listing: /hooks/ and /status/ must stay open
        indexVhost.locations."/".extraConfig = ''
          if ($http_x_gate != "open") {
            return 401;
          }
        '';
        artifactUrlBase = "http://127.0.0.1:8080/repos";
        hookRateLimit = "600r/m";
        accessLogFormat = "withHost";
        static.sites.demo = {
          repo = "owner/demo";
          secretFile = "/etc/muelle-demo";
          domain = "demo.test";
          extraConfig = "add_header X-Demo yes always;";
          previewApex = "demo.test";
          immutablePaths = [ "/_astro/" ];
        };
        static.sites.pub = {
          repo = "owner/pub";
          secretFile = "/etc/muelle-pub";
          domain = "pub.test";
          previewApex = "pub.test";
          publicPreviews = true;
          headers = {
            X-Frame-Options = null;
            Content-Security-Policy = "frame-ancestors https://partner.test";
          };
          # stand-in for an auth gate: public previews must not go through it
          previewVhost.locations."/".extraConfig = ''
            if ($http_x_gate != "open") {
              return 401;
            }
          '';
        };
        static.sites.prodonly = {
          repo = "owner/prodonly";
          secretFile = "/etc/muelle-prodonly";
          prodUrl = "https://prodonly.test";
          envs = [ "prod" ];
        };
        wordpress.sites.blog = {
          domain = "wp.test";
          caching.enable = true;
          headers.X-Muelle-Test = "wp";
          backup.maintenanceMode = "full";
        };
        # a local repository: no secrets, no SSH
        backups.destinations.local.repo = "/var/lib/borg-test";
        backups.retention.daily = 2;
        # previews of the backups, run by this host's own agent
        agent.enable = true;
        agent.previews.enable = true;
        previews.enable = true;
      };
      systemd.tmpfiles.settings."borg-test"."/var/lib/borg-test".d = {
        user = "muelle-backup";
        group = "muelle-backup";
        mode = "0700";
      };
      # a local-path destination must be writable by the unit (see the backups guide)
      systemd.services.muelle-backup.serviceConfig.ReadWritePaths = [ "/var/lib/borg-test" ];
      systemd.services."muelle-backup@".serviceConfig.ReadWritePaths = [ "/var/lib/borg-test" ];
      systemd.services.muelle-backups-inventory.serviceConfig.ReadWritePaths = [ "/var/lib/borg-test" ];
    };

  testScript = ''
    import json, re, time

    def no_failed_units():
        failed = machine.succeed("systemctl list-units --state=failed 'muelle-preview*' --no-legend; true").strip()
        if failed:
            why = machine.succeed("for u in $(systemctl list-units --state=failed 'muelle-preview*' --no-legend | sed 's/^[^a-z]*//' | cut -d' ' -f1); do journalctl -u $u --no-pager -n 12; done; true")
            raise Exception("units left failed:\n" + failed + "\n" + why)


    machine.wait_for_unit("nginx.service")
    machine.wait_for_unit("webhook.service")
    machine.wait_for_open_port(443)
    machine.wait_for_open_port(9077)

    RESOLVE = " ".join(f"--resolve {h}:443:127.0.0.1" for h in
      ["muelle.test", "demo.test", "next.demo.test", "next-demo.muelle.test", "prod-demo.muelle.test",
       "next.pub.test", "next-pub.muelle.test", "prod.pub.test"])
    counter = [0]

    def make_artifact(name, content, kind="zip", site="demo"):
        machine.succeed(f"rm -rf /tmp/build && mkdir -p /tmp/build/dist/_astro && echo '{content}' > /tmp/build/dist/index.html")
        machine.succeed("echo 'body{}' > /tmp/build/dist/_astro/a.css")
        machine.succeed("mkdir -p /srv/artifacts/repos/owner/demo /srv/artifacts/repos/owner/prodonly /srv/artifacts/repos/owner/pub")
        path = f"/srv/artifacts/repos/owner/{site}/{name}"
        if kind == "zip":
            machine.succeed(f"cd /tmp/build && zip -qr {path} dist")
        else:
            machine.succeed(f"tar -czf {path} -C /tmp/build dist")
        return path, machine.succeed(f"sha256sum {path} | cut -d' ' -f1").strip()

    def post(site, payload, secret, expect_code=200):
        counter[0] += 1
        payload.setdefault("id", f"test-{counter[0]:04d}-{int(time.time())}")
        payload.setdefault("ts", int(machine.succeed("date +%s").strip()))
        payload.setdefault("site", site)
        payload.setdefault("branch", "main")
        body = json.dumps(payload)
        machine.succeed(f"cat > /tmp/body.json <<'EOF'\n{body}\nEOF")
        machine.succeed("truncate -s -1 /tmp/body.json")
        sig = machine.succeed(f"openssl dgst -sha256 -hmac {secret} -r /tmp/body.json | cut -d' ' -f1").strip()
        out = machine.succeed(
          f"curl -sk {RESOLVE} -o /tmp/resp -w '%{{http_code}}' "
          f"-H 'Content-Type: application/json' -H 'X-Muelle-Signature: sha256={sig}' "
          f"--data-binary @/tmp/body.json https://muelle.test/hooks/{site}"
        )
        resp = machine.succeed("cat /tmp/resp")
        assert out == str(expect_code), f"expected {expect_code}, got {out}: {resp}"
        return payload["id"], resp

    def wait_status(id, want="success"):
        for _ in range(60):
            s = json.loads(machine.succeed(f"curl -sk {RESOLVE} https://muelle.test/status/{id}"))
            if s["state"] in ("success", "failure"):
                assert s["state"] == want, f"status: {s}"
                return s
            time.sleep(1)
        raise Exception(f"timeout waiting for {id}")

    def deploy(site, env, sha, name, branch="main", secret="deadbeef", **kw):
        path, digest = make_artifact(name, f"{env}-{sha[:7]}", site=site, **kw)
        return post(site, {
            "action": "deploy", "env": env, "sha": sha, "branch": branch,
            "artifact_url": f"http://127.0.0.1:8080/repos/owner/{site}/{name}",
            "sha256": digest, "token": "ghs_dummy",
        }, secret)

    SHA1 = "1" * 40
    SHA2 = "2" * 40

    with subtest("prod deploy"):
        id, _ = deploy("demo", "prod", SHA1, "a.zip")
        s = wait_status(id)
        assert s["url"] == "https://demo.test", s
        machine.succeed(f"curl -sk {RESOLVE} https://demo.test/ | grep prod-1111111")

    with subtest("prod vhost declared by muelle"):
        machine.succeed(f"curl -skI {RESOLVE} https://demo.test/ | grep -i '^x-demo: yes'")
        machine.succeed(f"curl -skf {RESOLVE} https://demo.test/index | grep prod-1111111")
        machine.succeed(f"curl -skf {RESOLVE} https://demo.test/extra | grep extra")
        machine.succeed("grep -q '^demo.test GET / ' /var/log/nginx/demo-access.log")
        loc = machine.succeed(f"curl -s {RESOLVE} --resolve demo.test:80:127.0.0.1 -o /dev/null -w '%{{redirect_url}}' http://demo.test/")
        assert loc == "https://demo.test/", loc

    with subtest("prod redeploy with tarball flips current"):
        id, _ = deploy("demo", "prod", SHA2, "b.tar.gz", kind="tar")
        wait_status(id)
        machine.succeed(f"curl -sk {RESOLVE} https://demo.test/ | grep prod-2222222")
        # the previous release is kept, current is the new one
        machine.succeed(f"muelle releases demo prod | grep -E '^[*][[:space:]]+{SHA2}[[:space:]]'")
        machine.succeed(f"muelle releases demo prod | grep -E '^[[:space:]]+{SHA1}[[:space:]]'")

    with subtest("next deploy and apex redirect"):
        id, _ = deploy("demo", "next", SHA1, "c.zip")
        wait_status(id)
        machine.succeed(f"curl -sk {RESOLVE} https://next-demo.muelle.test/ | grep next-1111111")
        loc = machine.succeed(f"curl -sk {RESOLVE} -o /dev/null -w '%{{redirect_url}}' https://next.demo.test/x")
        assert loc == "https://next-demo.muelle.test/x", loc
        # prod is never served under the muelle domain
        machine.fail(f"curl -skf {RESOLVE} https://prod-demo.muelle.test/")
        idx = json.loads(machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/index.json"))
        assert [(e["site"], e["env"], e["url"]) for e in idx["entries"]] == [("demo", "next", "https://next-demo.muelle.test")], idx
        machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/ | grep -F 'href=\"https://next-demo.muelle.test\"'")
        # the gate on the listing leaves /hooks/ and /status/ (used above) alone
        code = machine.succeed(f"curl -sk {RESOLVE} -o /dev/null -w '%{{http_code}}' https://muelle.test/index.json")
        assert code == "401", code

    with subtest("security headers"):
        def headers(url, extra=""):
            return machine.succeed(f"curl -skI {RESOLVE} {extra} {url}").lower()
        for url in ["https://demo.test/", "https://next-demo.muelle.test/", "https://next.demo.test/",
                    "https://muelle.test/", f"https://muelle.test/status/{id}"]:
            h = headers(url, "-H 'X-Gate: open'")
            assert "strict-transport-security: max-age=31536000\r\n" in h, (url, h)
            assert "x-content-type-options: nosniff" in h, (url, h)
        for url in ["https://muelle.test/", f"https://muelle.test/status/{id}"]:
            h = headers(url, "-H 'X-Gate: open'")
            assert "content-security-policy: default-src 'none'" in h, (url, h)
            assert "cache-control: no-store" in h, (url, h)
        h = headers("https://demo.test/")
        assert "referrer-policy: strict-origin-when-cross-origin" in h, h
        assert "x-frame-options: deny" in h, h
        assert "content-security-policy: frame-ancestors 'none'" in h, h
        # the listing sends its own strict CSP and referrer policy, once
        h = headers("https://muelle.test/", "-H 'X-Gate: open'")
        assert h.count("content-security-policy:") == 1 and h.count("referrer-policy:") == 1, h
        assert "referrer-policy: no-referrer" in h, h

    with subtest("immutable paths"):
        for url in ["https://demo.test", "https://next-demo.muelle.test"]:
            h = headers(f"{url}/_astro/a.css")
            assert "cache-control: public, max-age=31536000, immutable" in h, (url, h)
            assert "strict-transport-security" in h and "x-frame-options" in h, (url, h)
            assert "cache-control" not in headers(f"{url}/"), url
            # a missing file is not cached
            assert "cache-control" not in headers(f"{url}/_astro/missing.css"), url

    with subtest("preview deploy and teardown"):
        id, resp = deploy("demo", "preview", SHA2, "d.zip", branch="feat/x")
        url = json.loads(resp)["url"]
        host = url.removeprefix("https://")
        wait_status(id)
        machine.succeed(f"curl -sk --resolve {host}:443:127.0.0.1 {url}/ | grep preview-2222222")
        page = machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/")
        assert url in page and "feat/x" in page, page
        id, _ = post("demo", {"action": "teardown", "env": "preview", "branch": "feat/x"}, "deadbeef")
        wait_status(id)
        machine.succeed(f"curl -sk --resolve {host}:443:127.0.0.1 -o /dev/null -w '%{{http_code}}' {url}/ | grep 404")
        page = machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/")
        assert url not in page and "next-demo.muelle.test" in page, page

    with subtest("public previews on the apex"):
        id, _ = deploy("pub", "next", SHA1, "p1.zip", secret="f00dface")
        assert wait_status(id)["url"] == "https://next.pub.test"
        machine.succeed(f"curl -skf {RESOLVE} https://next.pub.test/ | grep next-1111111")
        h = machine.succeed(f"curl -skI {RESOLVE} https://next.pub.test/").lower()
        assert "x-robots-tag: noindex, nofollow" in h and "strict-transport-security" in h, h
        # per-site headers: framing allowed for one origin
        assert "x-frame-options" not in h, h
        assert "content-security-policy: frame-ancestors https://partner.test" in h, h
        # the muelle domain vhost keeps its gate
        code = machine.succeed(f"curl -sk {RESOLVE} -o /dev/null -w '%{{http_code}}' https://next-pub.muelle.test/")
        assert code == "401", code
        machine.fail(f"curl -skf {RESOLVE} https://prod.pub.test/")
        id, resp = deploy("pub", "preview", SHA2, "p2.zip", branch="feat/p", secret="f00dface")
        url = json.loads(resp)["url"]
        assert re.fullmatch(r"https://[0-9a-f]{8}\.pub\.test", url), url
        wait_status(id)
        host = url.removeprefix("https://")
        machine.succeed(f"curl -skf --resolve {host}:443:127.0.0.1 {url}/ | grep preview-2222222")
        idx = json.loads(machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/index.json"))
        assert {e["url"] for e in idx["entries"] if e["site"] == "pub"} == {"https://next.pub.test", url}, idx

    # webhook answers an HMAC mismatch with 500 "Error occurred while evaluating hook rules."
    with subtest("wordpress site"):
        machine.wait_for_unit("phpfpm-wpwp.service")
        machine.wait_for_unit("mysql.service")
        wp = "curl -sk --resolve wp.test:443:127.0.0.1"
        # PHP runs through the pool: without wp-config.php, WordPress offers its setup
        machine.succeed(f"{wp} -o /tmp/wp -w '%{{http_code}}' https://wp.test/wp-admin/setup-config.php | grep 200")
        machine.succeed("grep -i wordpress /tmp/wp")
        # page cache in front of PHP, bypassed for wp-admin
        machine.succeed(f"{wp} -D - -o /dev/null https://wp.test/wp-admin/setup-config.php | grep -i 'X-FastCGI-Cache: BYPASS'")
        # deny rules
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/readme.html | grep 403")
        # before the PHP location: never handed to the pool
        machine.succeed("install -d /var/www/wordpress/wp.test/wp-content/uploads && echo '<?php echo 1;' > /var/www/wordpress/wp.test/wp-content/uploads/x.php")
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/wp-content/uploads/x.php | grep 403")
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/wp-config.php | grep 403")
        # core includes are denied; plugin PHP is run; the TinyMCE loader is not denied
        machine.succeed("install -d /var/www/wordpress/wp.test/wp-includes /var/www/wordpress/wp.test/wp-content/plugins/form && echo '<?php echo 1;' | tee /var/www/wordpress/wp.test/wp-includes/probe.php /var/www/wordpress/wp.test/wp-content/plugins/form/submit.php")
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/wp-includes/probe.php | grep 403")
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/wp-content/plugins/form/submit.php | grep 200")
        # images carry the site's headers and are shareable by caches
        machine.succeed("echo x > /var/www/wordpress/wp.test/wp-content/uploads/a.png")
        machine.succeed(f"{wp} -s -o /dev/null -D - https://wp.test/wp-content/uploads/a.png | grep -i 'x-muelle-test: wp'")
        machine.fail(f"{wp} -s -o /dev/null -D - https://wp.test/wp-content/uploads/a.png | grep -i 'cache-control:.*private'")
        # without wp-config.php, / redirects: cached like any page, then purged
        # from the host itself
        cache = f"{wp} -s -o /dev/null -D - https://wp.test/ | grep -i x-fastcgi-cache"
        machine.succeed(f"{cache} | grep -i miss")
        machine.succeed(f"{cache} | grep -i hit")
        machine.succeed(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/purge/ | grep 200")
        machine.succeed(f"{cache} | grep -i miss")
        # purge also from IPv6 loopback
        machine.succeed("curl -sk --resolve 'wp.test:443:[::1]' -o /dev/null -w '%{http_code}' https://wp.test/purge/ | grep 200")
        # only a path that starts with /purge/ is the purge location
        machine.fail(f"{wp} -o /dev/null -w '%{{http_code}}' https://wp.test/blog/purge/x | grep 403")
        # a response that sets a cookie is never cached
        machine.succeed("echo '<?php setcookie(\"visitor\", \"1\"); echo 1;' > /var/www/wordpress/wp.test/cookie.php")
        for _ in range(2):
            machine.succeed(f"{wp} -s -o /dev/null -D - https://wp.test/cookie.php | grep -i set-cookie")
            machine.fail(f"{wp} -s -o /dev/null -D - https://wp.test/cookie.php | grep -i 'x-fastcgi-cache: hit'")
        # wp-config.php private to the site's user, also when the directory above
        # root belongs to another (non-root) user: tmpfiles would refuse to cross it
        machine.succeed("chown nobody /var/www/wordpress")
        machine.succeed("install -o wpwp -g wpwp -m 666 /dev/null /var/www/wordpress/wp.test/wp-config.php")
        machine.succeed("systemctl start muelle-wp-config-wpwp.service")
        machine.succeed("test \"$(stat -c '%a %U %G' /var/www/wordpress/wp.test/wp-config.php)\" = '600 wpwp wpwp'")
        # a file the site's user does not own cannot be fixed by it: the unit fails
        machine.succeed("chown root /var/www/wordpress/wp.test/wp-config.php")
        machine.fail("systemctl start muelle-wp-config-wpwp.service")
        # a symlink is not followed
        machine.succeed("ln -sf /etc/hostname /var/www/wordpress/wp.test/wp-config.php")
        machine.fail("systemctl start muelle-wp-config-wpwp.service")
        machine.succeed("rm /var/www/wordpress/wp.test/wp-config.php && chown root /var/www/wordpress")
        # PHP is confined to the site: its own files yes, the rest of the host no
        machine.succeed("echo secret > /var/lib/outside && chmod 644 /var/lib/outside")
        machine.succeed("echo '<?php echo file_exists(__FILE__) ? \"own\" : \"no\"; echo @file_get_contents(\"/var/lib/outside\") === false ? \"|blocked\" : \"|open\";' > /var/www/wordpress/wp.test/probe.php")
        machine.succeed(f"{wp} https://wp.test/probe.php | grep -F 'own|blocked'")
        machine.succeed("rm /var/www/wordpress/wp.test/probe.php /var/lib/outside")
        # the pool's socket is only for nginx
        machine.succeed("test \"$(stat -c '%a %U' /run/phpfpm/wpwp.sock)\" = '660 nginx'")
        # database and user, authenticated through the unix socket as the site user
        machine.succeed("runuser -u wpwp -- mysql -N -e 'select 1' wpwp")
        machine.fail("runuser -u nobody -- mysql -N -e 'select 1' wpwp")

    with subtest("site inventory"):
        # install WordPress (offline): the inventory needs wp-config.php and tables
        root = "/var/www/wordpress/wp.test"
        # the copy from the store is read-only: hand it to the site user, writable
        machine.succeed(f"chown -R wpwp:wpwp {root} && chmod -R u+w {root}")
        wp = f"runuser -u wpwp -- wp --path={root}"
        machine.succeed(f"{wp} config create --dbname=wpwp --dbuser=wpwp --dbpass= --dbhost=localhost:/run/mysqld/mysqld.sock --skip-check")
        machine.succeed(f"{wp} core install --url=https://wp.test --title=t --admin_user=a --admin_password=a --admin_email=a@example.test --skip-email")
        # the editors are off by default (a must-use plugin), installing is not
        machine.succeed("systemctl restart muelle-wp-mu-plugins-wpwp.service")
        out = machine.succeed(f"{wp} eval 'echo (defined(\"DISALLOW_FILE_EDIT\") ? \"edit\" : \"no\") . \"|\" . (defined(\"DISALLOW_FILE_MODS\") ? \"mods\" : \"nomods\");'")
        # wp-cli prints PHP deprecation notices to stdout: the answer is the last line
        assert out.strip().splitlines()[-1] == "edit|nomods", out
        # the unit runs as the site's user and every hour: a deleted link comes back
        mu = f"{root}/wp-content/mu-plugins"
        machine.succeed("systemctl cat muelle-wp-mu-plugins-wpwp.service | grep -x 'User=wpwp'")
        machine.succeed("systemctl list-timers --all | grep muelle-wp-mu-plugins-wpwp.timer")
        machine.succeed(f"rm {mu}/muelle-file-mods.php")
        machine.succeed("systemctl start muelle-wp-mu-plugins-wpwp.service")
        machine.succeed(f"test -L {mu}/muelle-file-mods.php")
        # a link planted in place of mu-plugins, to a directory the site's user cannot write
        machine.succeed(f"install -d -m 700 /root/elsewhere && mv {mu} {mu}.real && ln -s /root/elsewhere {mu}")
        machine.fail("systemctl start muelle-wp-mu-plugins-wpwp.service")
        machine.succeed("test -z \"$(ls -A /root/elsewhere)\"")
        machine.succeed(f"rm {mu} && mv {mu}.real {mu} && systemctl start muelle-wp-mu-plugins-wpwp.service")
        machine.succeed("systemctl is-active muelle-site-blog.socket")
        out = json.loads(machine.succeed("muelle inventory blog --refresh"))
        inv = out["blog"]
        assert inv["kind"] == "wordpress" and "error" not in inv, inv
        assert re.fullmatch(r"\d+\.\d+(\.\d+)?", inv["core"]["version"]), inv
        assert inv["db"]["bytes"] > 0 and inv["disk"]["files"] > 0, inv
        assert isinstance(inv["plugins"]["items"], list), inv
        # no network in the VM: update checks and checksums fail in place, nothing else does
        assert "ok" in inv["checksums"], inv
        # cached, readable by muelle only
        machine.succeed("test -f /var/lib/muelle/inventory/blog.json")
        machine.succeed("[ \"$(stat -c %a /var/lib/muelle/inventory)\" = 750 ]")
        # static: read directly
        out = json.loads(machine.succeed("muelle inventory demo --refresh"))
        assert [s["slot"] for s in out["demo"]["slots"]][:2] == ["prod", "next"], out
        # the timer's service refreshes what is cached (WordPress); static sites are never cached
        machine.succeed("systemctl start muelle-inventory.service")
        machine.succeed("jq -e '.version == 1 and .error == null and .data.core' /var/lib/muelle/inventory/blog.json")
        machine.fail("test -e /var/lib/muelle/inventory/prodonly.json /var/lib/muelle/inventory/demo.json")
        # only the muelle-site group may connect; only whitelisted actions run
        sock = "UNIX-CONNECT:/run/muelle/site/blog.sock"
        machine.fail(f"echo '{{\"action\": \"inventory\"}}' | runuser -u nobody -- socat - {sock}")
        # -t: socat gives up 0.5s after its input ends, before the helper has started Python
        resp = json.loads(machine.succeed(f"echo '{{\"action\": \"rm\"}}' | runuser -u muelle -- socat -t 30 - {sock}"))
        assert resp == {"ok": False, "error": "unknown action 'rm'"}, resp

    with subtest("site backup"):
        borg = "runuser -u muelle-backup -- env BORG_BASE_DIR=/tmp/borg-test-base borg"
        repo = "/var/lib/borg-test"
        root = "/var/www/wordpress/wp.test"
        machine.succeed(f"{borg} init --encryption=none {repo}")
        # a cache that must be left out (the directory stays) and a file that must be kept
        machine.succeed(f"install -d -o wpwp -g wpwp {root}/wp-content/cache {root}/wp-content/uploads")
        machine.succeed(f"echo x > {root}/wp-content/cache/junk && echo y > {root}/wp-content/uploads/keep.txt")
        machine.succeed("systemctl start muelle-backup.service || { cat /var/lib/muelle/backups/blog.run.json; false; }")
        out = json.loads(machine.succeed("muelle backups blog"))
        inv = out["sites"]["blog"]
        assert inv["stale"] is False and inv["destinations"]["local"]["archives"] == 1, inv
        assert inv["last_run"]["ok"] is True, inv
        print(inv)  # real shape of borg's stats, for the record
        name = machine.succeed(f"{borg} list --short {repo}").split()[0]
        assert re.fullmatch(r"wordpress_blog_\d{8}T\d{6}Z", name), name
        listing = machine.succeed(f"{borg} list {repo}::{name}")
        assert "wp-content/uploads/keep.txt" in listing and "db.sql" in listing, listing
        assert "wp-content/cache/junk" not in listing, listing
        assert re.search(r"wp-content/cache$", listing, re.M), "the directory itself is archived: " + listing
        # dump directory cleaned, maintenance mode left off
        machine.fail("test -e /var/lib/muelle-backup-dumps/blog/db.sql")
        machine.succeed(f"runuser -u wpwp -- wp --path={root} maintenance-mode status | grep -i 'not active'")
        # one site by hand: the instance runs the same code; two archives now
        machine.succeed("systemctl start muelle-backup@blog.service")
        machine.succeed("muelle backups blog | jq -e '.sites.blog.destinations.local.archives == 2'")
        # a run of one site also refreshes the repository sizes
        machine.succeed("muelle backups | jq -e '.destinations.local.total_size > 0 and .destinations.local.cache.fresh'")
        # the inventory unit refreshes them too, and drops nothing that still exists
        machine.succeed("systemctl start muelle-backups-inventory.service")
        machine.succeed("muelle backups | jq -e '.destinations.local.total_size > 0'")
        machine.succeed("test -f /var/lib/muelle/backups/inventory/blog.json")
        # a site already in maintenance mode is backed up and left in it
        machine.succeed(f"runuser -u wpwp -- wp --path={root} maintenance-mode activate")
        machine.succeed("systemctl start muelle-backup@blog.service")
        machine.succeed("jq -e '.maintenance_was_active == true and .ok == true' /var/lib/muelle/backups/blog.run.json")
        machine.succeed(f"runuser -u wpwp -- wp --path={root} maintenance-mode status | grep -iv 'not active'")
        machine.succeed(f"runuser -u wpwp -- wp --path={root} maintenance-mode deactivate")

    with subtest("site helper limits"):
        # a table lock held by the site's own user (on a table WordPress does not read to start) makes only the dump wait
        hold = lambda secs: machine.execute(
            f"runuser -u wpwp -- mysql wpwp -e 'LOCK TABLES wp_commentmeta WRITE; SELECT SLEEP({secs})' >/dev/null 2>&1 &"
        )
        dumps = "/var/lib/muelle-backup-dumps/blog"
        # longer than timeoutSec (90), shorter than dumpTimeoutSec (120): the backup completes
        hold(100)
        machine.sleep(2)
        machine.succeed("systemctl start muelle-backup@blog.service || { cat /var/lib/muelle/backups/blog.run.json; false; }")
        machine.succeed("jq -e '.ok == true' /var/lib/muelle/backups/blog.run.json")
        machine.wait_until_succeeds("! pgrep -u wpwp -f 'SLEEP'")
        # longer than dumpTimeoutSec: the helper stops the dump, answers a timeout and leaves nothing behind
        hold(150)
        machine.sleep(2)
        machine.fail("systemctl start muelle-backup@blog.service")
        machine.succeed("jq -e '.ok == false and (.error | test(\"timed out after 120 s\"))' /var/lib/muelle/backups/blog.run.json")
        machine.fail(f"test -e {dumps}/db.sql || test -e {dumps}/db.sql.tmp")
        machine.succeed(f"runuser -u wpwp -- wp --path={root} maintenance-mode status | grep -i 'not active'")
        machine.wait_until_succeeds("! pgrep -u wpwp -f 'SLEEP'", timeout=90)

    with subtest("backup preview"):
        archive = sorted(machine.succeed(f"{borg} list --short {repo}").split())[-1]
        machine.wait_for_unit("muelle-agent.service")
        machine.wait_for_file("/run/muelle/agent.sock")
        # the backup user reaches the site helpers and nothing else of muelle's sockets
        connect = lambda user, sock: f"runuser -u {user} -- socat -u /dev/null UNIX-CONNECT:{sock}"
        machine.succeed(connect("muelle-backup", "/run/muelle/site/blog.sock"))
        machine.fail(connect("muelle-backup", "/run/muelle/agent.sock"))
        machine.fail(connect("muelle-backup", "/run/muelle/preview.sock"))
        machine.succeed(connect("muelle", "/run/muelle/agent.sock"))
        # a mounted archive must not stop the next backup: no repository lock is held
        out = json.loads(machine.succeed(f"muelle preview start blog {archive} --ttl 10m"))
        label, host = out["label"], out["public_host"]
        assert re.fullmatch(r"blog-[0-9a-f]{6}", label) and host == f"{label}.muelle.test", out
        assert out["url"] == f"https://{host}/" and out["state"] == "ready", out
        curl = f"curl -sk --resolve {host}:443:127.0.0.1"
        # the site as of the backup answers, behind the proxy that adds the banner
        # the VM's WordPress has no theme, so its front page is empty: the login screen has a body
        front = machine.succeed(f"{curl} https://{host}/wp-login.php")
        assert "/__muelle/banner.js" in front, front
        assert "https://wp.test" not in front, front
        assert host in front, front
        info = json.loads(machine.succeed(f"{curl} https://{host}/__muelle/preview.json"))
        assert info["archive"] == archive and info["site"] == "blog", info
        machine.succeed(f"{curl} -o /dev/null -w '%{{http_code}}' https://{host}/ | grep 200")
        machine.succeed(f"{curl} https://{host}/__muelle/banner.js | grep -F 'Backup preview'")
        # the restored database answers (the installed site's title, not the install screen)
        assert "install.php" not in machine.succeed(f"{curl} -I https://{host}/"), "the site is installed"
        # what runs the site's code is cut off from the network and from the host's files
        for n in ["db", "import", "php", "web"]:
            machine.succeed(f"systemctl show muelle-preview-{n}@{label}.service -p PrivateNetwork | grep yes")
        machine.succeed(f"systemctl show muelle-preview-php@{label}.service -p User | grep muelle-preview")
        # the archive is mounted by the backup identity, read-only, and held no lock
        machine.succeed(f"mount | grep muelle-preview/{label}/mnt | grep -E 'ro[,)]'")
        machine.succeed("systemctl start muelle-backup@blog.service || { cat /var/lib/muelle/backups/blog.run.json; false; }")
        machine.succeed("muelle backups blog | jq -e '.sites.blog.destinations.local.archives >= 3'")
        # writes land in the overlay, never in the archive or in the site
        machine.fail(f"touch /var/lib/muelle-preview/{label}/mnt/var/x")
        # listing and extension: what is left is computed when read
        lst = json.loads(machine.succeed("muelle preview list"))["previews"]
        assert [p["label"] for p in lst] == [label] and 0 < lst[0]["remaining"] <= 600, lst
        ext = json.loads(machine.succeed(f"muelle preview extend {label} 1h"))
        assert ext["remaining"] > 3000, ext
        # the helper and the agent only answer to their groups
        machine.fail("runuser -u nobody -- socat - UNIX-CONNECT:/run/muelle/preview.sock </dev/null")
        machine.fail("runuser -u nobody -- socat - UNIX-CONNECT:/run/muelle/agent.sock </dev/null")
        # a second start of the same archive is the same preview
        again = json.loads(machine.succeed(f"muelle preview start blog {archive}"))
        assert again["existing"] is True and again["label"] == label, again
        # a made-up archive fails and leaves nothing behind
        machine.fail("muelle preview start blog wordpress_blog_20200101T000000Z")
        machine.succeed("ls /var/lib/muelle-preview | grep -v -e records -e " + label + " && false || true")
        machine.succeed(f"muelle preview stop {label}")
        no_failed_units()
        machine.fail(f"test -e /var/lib/muelle-preview/{label}")
        machine.fail(f"test -e /run/muelle/preview/{label}")
        machine.fail("mount | grep muelle-preview")
        machine.succeed("systemctl is-active muelle-preview@" + label + ".target && false || true")
        assert json.loads(machine.succeed("muelle preview list"))["previews"] == []
        # the sweep ends a preview whose time is up
        short = json.loads(machine.succeed(f"muelle preview start blog {archive} --ttl 60s"))["label"]
        time.sleep(62)
        machine.succeed("systemctl start muelle-preview-sweep.service")
        machine.fail(f"test -e /var/lib/muelle-preview/{short}")
        no_failed_units()
        machine.fail("mount | grep muelle-preview")

    with subtest("bad signature is rejected"):
        _, r = post("demo", {"action": "deploy", "env": "prod"}, "wrong", expect_code=500)
        assert "hook rules" in r, r

    with subtest("secret of another site is rejected"):
        _, r = post("demo", {"action": "deploy", "env": "prod"}, "cafebabe", expect_code=500)
        assert "hook rules" in r, r

    with subtest("validation errors"):
        _, r = post("prodonly", {"action": "deploy", "env": "preview", "sha": SHA1, "sha256": "0" * 64,
                                  "artifact_url": "http://127.0.0.1:8080/repos/owner/prodonly/x"}, "cafebabe", expect_code=500)
        assert "not allowed" in r, r
        _, r = post("demo", {"action": "deploy", "env": "prod", "sha": SHA1, "sha256": "0" * 64,
                              "artifact_url": "http://127.0.0.1:8080/repos/owner/other/x"}, "deadbeef", expect_code=500)
        assert "artifact_url not allowed" in r, r
        _, r = post("demo", {"action": "deploy", "env": "prod", "ts": 1000000000}, "deadbeef", expect_code=500)
        assert "stale" in r, r
        _, r = post("demo", {"site": "prodonly", "action": "deploy", "env": "prod"}, "deadbeef", expect_code=500)
        assert "site does not match" in r, r
        _, r = post("demo", {"action": "deploy", "env": "prod", "branch": "feat/x", "sha": SHA1, "sha256": "0" * 64,
                              "artifact_url": "http://127.0.0.1:8080/repos/owner/demo/x"}, "deadbeef", expect_code=500)
        assert "may not deploy to prod" in r, r

    with subtest("unknown protocol is rejected"):
        _, r = post("demo", {"protocol": 2, "action": "deploy", "env": "prod"}, "deadbeef", expect_code=500)
        assert "unsupported protocol" in r, r

    with subtest("replayed id is rejected"):
        id, _ = deploy("demo", "next", SHA2, "e.zip")
        wait_status(id)
        _, r = post("demo", {"id": id, "action": "deploy", "env": "next", "sha": SHA2, "sha256": "0" * 64,
                              "artifact_url": "http://127.0.0.1:8080/repos/owner/demo/e.zip"}, "deadbeef", expect_code=500)
        assert "already used" in r, r

    with subtest("sha256 mismatch fails the deploy"):
        machine.succeed("echo junk > /srv/artifacts/repos/owner/demo/junk.zip")
        id, _ = post("demo", {"action": "deploy", "env": "next", "sha": SHA1, "sha256": "0" * 64,
                               "artifact_url": "http://127.0.0.1:8080/repos/owner/demo/junk.zip"}, "deadbeef")
        s = wait_status(id, "failure")
        assert "sha256 mismatch" in s["message"], s

    with subtest("symlinks in artifact are rejected"):
        machine.succeed("rm -rf /tmp/evil && mkdir /tmp/evil && ln -s /etc/passwd /tmp/evil/index.html")
        machine.succeed("tar -czf /srv/artifacts/repos/owner/demo/evil.tgz -C /tmp/evil .")
        digest = machine.succeed("sha256sum /srv/artifacts/repos/owner/demo/evil.tgz | cut -d' ' -f1").strip()
        id, _ = post("demo", {"action": "deploy", "env": "next", "sha": SHA1, "sha256": digest,
                               "artifact_url": "http://127.0.0.1:8080/repos/owner/demo/evil.tgz"}, "deadbeef")
        s = wait_status(id, "failure")
        assert "non-regular" in s["message"], s
        machine.succeed(f"curl -sk {RESOLVE} https://next-demo.muelle.test/ | grep next-2222222")

    def client(extra, check=True):
        env = {
            "MUELLE_ENDPOINT": "https://muelle.test", "MUELLE_SITE": "demo",
            "MUELLE_SECRET": "deadbeef", "MUELLE_DEPLOYMENTS": "false",
            "SSL_CERT_FILE": "/var/lib/acme/.minica/cert.pem",
            "MUELLE_POLL_INTERVAL": "1", "MUELLE_TIMEOUT": "60",
            "GITHUB_OUTPUT": "/tmp/gh-output", "GITHUB_RUN_ID": "99",
        } | extra
        cmd = "rm -f /tmp/gh-output; " + " ".join(f"{k}='{v}'" for k, v in env.items()) + " muelle-client"
        return machine.succeed(cmd) if check else machine.fail(cmd)

    with subtest("client deploys a preview and tears it down"):
        path, digest = make_artifact("client.zip", "client-preview")
        out = client({"MUELLE_ENV": "preview", "MUELLE_BRANCH": "feat/client", "MUELLE_SHA": "3" * 40,
                      "MUELLE_ARTIFACT_URL": "http://127.0.0.1:8080/repos/owner/demo/client.zip",
                      "MUELLE_SHA256": f"sha256:{digest}", "MUELLE_TOKEN": "ghs_dummy"})
        assert "muelle: success" in out, out
        url = machine.succeed("sed -n 's/^url=//p' /tmp/gh-output").strip()
        assert url.endswith("-demo.muelle.test"), url
        host = url.removeprefix("https://")
        machine.succeed(f"curl -sk --resolve {host}:443:127.0.0.1 {url}/ | grep client-preview")
        client({"MUELLE_ACTION": "teardown", "MUELLE_BRANCH": "feat/client"})
        machine.succeed(f"curl -sk --resolve {host}:443:127.0.0.1 -o /dev/null -w '%{{http_code}}' {url}/ | grep 404")

    with subtest("client fails on rejection and on failed deploys"):
        client({"MUELLE_SECRET": "wrong", "MUELLE_ACTION": "teardown", "MUELLE_BRANCH": "x"}, check=False)
        client({"MUELLE_ENV": "next", "MUELLE_BRANCH": "main", "MUELLE_SHA": "4" * 40,
                "MUELLE_ARTIFACT_URL": "http://127.0.0.1:8080/repos/owner/demo/junk.zip",
                "MUELLE_SHA256": "0" * 64}, check=False)

    with subtest("listing follows announce, abort and deploy"):
        def jobs():
            idx = json.loads(machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/index.json"))
            return idx, [(j["branch"], j["action"], j["state"]) for j in idx["jobs"] if j["branch"] == "feat/listed"]
        run = "https://github.com/owner/demo/actions/runs/99"
        common = {"GITHUB_REPOSITORY": "owner/demo", "MUELLE_ENV": "preview", "MUELLE_BRANCH": "feat/listed",
                  "MUELLE_SHA": "5" * 40}
        out = client(common | {"MUELLE_ACTION": "announce"})
        assert "muelle: announce recorded" in out, out
        idx, listed = jobs()
        assert listed == [("feat/listed", "announce", "queued")], idx
        assert [j["run_url"] for j in idx["jobs"] if j["branch"] == "feat/listed"] == [run], idx
        machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/ | grep -F 'http-equiv=\"refresh\"'")
        client(common | {"MUELLE_ACTION": "abort"})
        assert jobs()[1] == [("feat/listed", "abort", "failure")], jobs()
        # a deploy of the branch replaces the failure, and links its run
        _, digest = make_artifact("listed.zip", "listed")
        client(common | {"MUELLE_ARTIFACT_URL": "http://127.0.0.1:8080/repos/owner/demo/listed.zip",
                         "MUELLE_SHA256": digest, "MUELLE_TOKEN": "ghs_dummy"})
        idx, listed = jobs()
        assert listed == [], idx
        assert [e["run_url"] for e in idx["entries"] if e["branch"] == "feat/listed"] == [run], idx
        # a rejected notice only warns
        out = client(common | {"MUELLE_ACTION": "announce", "MUELLE_SECRET": "wrong"})
        assert "::warning::muelle announce not recorded" in out, out

    with subtest("service restarts cleanly and keeps serving"):
        machine.succeed("systemctl restart webhook.service")
        machine.wait_for_unit("webhook.service")
        machine.wait_for_open_port(9077)
        assert machine.succeed("pgrep -c -x webhook").strip() == "1"
        machine.succeed("! journalctl -u webhook | grep -q ghs_dummy")
        id, _ = deploy("demo", "next", SHA1, "after-restart.zip")
        wait_status(id)
        machine.succeed(f"curl -sk {RESOLVE} https://next-demo.muelle.test/ | grep next-1111111")

    with subtest("expired previews are pruned"):
        id, _ = deploy("demo", "preview", "3" * 40, "expiring.zip", branch="stale")
        slot = wait_status(id)["url"].removeprefix("https://").split("-")[0]
        meta = f"/var/www/muelle/demo/{slot}/meta.json"
        machine.succeed("systemctl list-timers | grep muelle-prune")
        machine.succeed("systemctl start muelle-prune.service")
        machine.succeed(f"muelle status demo | grep -E '^[[:space:]]+{slot}[[:space:]]+stale'")
        machine.succeed(f"sed -i 's/\"deployed_at\": \"[^\"]*\"/\"deployed_at\": \"2000-01-01T00:00:00Z\"/' {meta}")
        machine.succeed("systemctl start muelle-prune.service")
        machine.succeed(f"! muelle status demo | grep -q {slot}")
        # the timer's runs are not recorded as host jobs
        machine.succeed("! muelle jobs | grep -q prune")
        page = machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/index.json")
        assert "stale" not in page, page

    with subtest("dotdot paths are rejected"):
        machine.succeed("cd /tmp && rm -rf dd && mkdir -p dd/a && echo x > dd/x && cd dd/a && tar -czPf /srv/artifacts/repos/owner/demo/dd.tgz ../x")
        digest = machine.succeed("sha256sum /srv/artifacts/repos/owner/demo/dd.tgz | cut -d' ' -f1").strip()
        id, _ = post("demo", {"action": "deploy", "env": "next", "sha": SHA1, "sha256": digest,
                               "artifact_url": "http://127.0.0.1:8080/repos/owner/demo/dd.tgz"}, "deadbeef")
        s = wait_status(id, "failure")
        assert "'..'" in s["message"], s

    with subtest("admin CLI"):
        out = machine.succeed("muelle status demo")
        assert "next" in out and "https://next-demo.muelle.test" in out, out
        machine.succeed("muelle releases demo prod | grep -E '^[*][[:space:]]+2{40}[[:space:]]'")
        id, resp = deploy("demo", "preview", SHA1, "cli.zip", branch="feat/cli")
        wait_status(id)
        url = json.loads(resp)["url"]
        host = url.removeprefix("https://")
        machine.succeed("muelle teardown demo feat/cli | grep 'removed 1 preview'")
        machine.succeed(f"curl -sk --resolve {host}:443:127.0.0.1 -o /dev/null -w '%{{http_code}}' {url}/ | grep 404")
        # jobs updated in the same second have no defined order: pick the line
        [job] = [l.split() for l in machine.succeed("muelle jobs demo").splitlines() if " host-" in l]
        assert job[1] == "success", job
        for path in [f"/var/lib/muelle/status/{job[2]}.json", f"/var/lib/muelle/jobs/{job[2]}.json"]:
            assert machine.succeed(f"stat -c %U {path}").strip() == "muelle", path
        assert job[3:7] == ["demo", "teardown", "preview", "feat/cli"], job
        # hook jobs show what they deployed; the public status file does not
        machine.succeed(f"muelle jobs demo | grep -E '{id}[[:space:]]+demo[[:space:]]+deploy[[:space:]]+preview[[:space:]]+feat/cli'")
        s = json.loads(machine.succeed(f"curl -sk {RESOLVE} https://muelle.test/status/{id}"))
        assert "branch" not in s, s
        machine.succeed(f"muelle log {job[2]} | grep 'teardown of feat/cli (host)'")
        machine.fail("muelle rm demo prod")
        machine.succeed("muelle prune && muelle index")
        machine.succeed(f"muelle releases demo prod | grep -E '^[*][[:space:]]+{SHA2}[[:space:]]'")
  '';
}
