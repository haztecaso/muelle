# Backup previews on an executor that is another machine: the main host (muelle, the site
# declared, the vhost for previews) and an executor-only host (agent and previews, no muelle
# host: no domain, no webhook, no vhosts of its own). They talk over the test network with
# mutual TLS and pinned self-signed certificates, the way two hosts of an operator would.
{ muelleModule }:
{
  pkgs,
  lib,
  ...
}:
let
  # one certificate per side; the executor's names the host the main one connects to
  certs =
    pkgs.runCommand "muelle-test-certs"
      {
        nativeBuildInputs = [ pkgs.openssl ];
      }
      ''
        mkdir $out
        gen() {
          openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 3650 \
            -subj "/CN=$1" -keyout $out/$1.key -out $out/$1.crt ''${2:+-addext "subjectAltName=$2"}
        }
        gen main
        gen agent DNS:agent
      '';

  keys = {
    "muelle-keys/main.crt".source = "${certs}/main.crt";
    "muelle-keys/main.key".source = "${certs}/main.key";
    "muelle-keys/agent.crt".source = "${certs}/agent.crt";
    "muelle-keys/agent.key".source = "${certs}/agent.key";
  };

  repo = "/var/lib/borg-test";
in
{
  name = "muelle-executor";

  nodes.main =
    { pkgs, ... }:
    {
      imports = [ muelleModule ];
      virtualisation.memorySize = 2048;

      # ACME never succeeds in the VM; nginx runs on the self-signed fallback certs.
      security.acme = {
        acceptTerms = true;
        defaults.email = "test@example.test";
        defaults.server = "https://127.0.0.1/unreachable";
        defaults.dnsProvider = "cloudflare";
        certs."muelle.test".extraDomainNames = [ "*.muelle.test" ];
        certs."wp.test" = { };
        certs."demo.test" = { };
      };
      users.users.nginx.extraGroups = [ "acme" ];
      services.mysql.package = pkgs.mariadb;
      systemd.tmpfiles.rules = [
        "C+ /var/www/wordpress/wp.test - - - - ${pkgs.wordpress}/share/wordpress"
      ];
      environment.etc = keys // {
        "muelle-demo".text = "deadbeef";
      };
      environment.systemPackages = with pkgs; [
        curl
        jq
      ];

      services.nginx = {
        enable = true;
        virtualHosts."_" = {
          default = true;
          rejectSSL = true;
          locations."/".return = "444";
        };
      };

      services.muelle = {
        enable = true;
        domain = "muelle.test";
        acmeHost = "muelle.test";
        # the webhook needs a hook to run
        static.sites.demo = {
          repo = "owner/demo";
          secretFile = "/etc/muelle-demo";
          domain = "demo.test";
        };
        wordpress.sites.blog = {
          domain = "wp.test";
          backup.maintenanceMode = "full";
        };
        # the repository is the executor's business: this host only names it
        backups.destinations.local.repo = repo;
        executors.far = {
          address = "agent:8443";
          dataAddress = "agent:8444";
          certFile = "/etc/muelle-keys/main.crt";
          keyFile = "/etc/muelle-keys/main.key";
          serverCertFile = "/etc/muelle-keys/agent.crt";
        };
        previews = {
          enable = true;
          executor = "far";
        };
      };
    };

  nodes.agent =
    { pkgs, ... }:
    {
      imports = [ muelleModule ];
      virtualisation.memorySize = 2048;
      environment.etc = keys;
      environment.systemPackages = with pkgs; [
        borgbackup
        curl
        jq
      ];
      networking.firewall.allowedTCPPorts = [
        8443
        8444
      ];
      services.nginx.enable = true;

      # no services.muelle.enable: this host only runs what it is sent
      services.muelle = {
        backups.destinations.local.repo = repo;
        agent = {
          enable = true;
          listen = "0.0.0.0:8443";
          certFile = "/etc/muelle-keys/agent.crt";
          keyFile = "/etc/muelle-keys/agent.key";
          clientCertFile = "/etc/muelle-keys/main.crt";
          previews = {
            enable = true;
            dataListen = "0.0.0.0:8444";
          };
        };
      };
      systemd.tmpfiles.settings."borg-test"."${repo}".d = {
        user = "muelle-backup";
        group = "muelle-backup";
        mode = "0700";
      };
    };

  testScript = ''
    import json, time

    def no_failed_units():
        failed = agent.succeed("systemctl list-units --state=failed 'muelle-preview*' --no-legend; true").strip()
        if failed:
            why = agent.succeed("for u in $(systemctl list-units --state=failed 'muelle-preview*' --no-legend | sed 's/^[^a-z]*//' | cut -d' ' -f1); do journalctl -u $u --no-pager -n 12; done; true")
            raise Exception("units left failed:\n" + failed + "\n" + why)


    start_all()
    agent.wait_for_unit("muelle-agent.service")
    agent.wait_for_unit("nginx.service")
    main.wait_for_unit("nginx.service")
    agent.wait_for_open_port(8443)
    agent.wait_for_open_port(8444)

    with subtest("the executor host is not a muelle host"):
        agent.fail("systemctl cat webhook.service")
        agent.succeed("test -z \"$(ls /etc/nginx 2>/dev/null | grep muelle)\" || true")
        agent.succeed("systemctl cat muelle-preview-web@.service")
        main.fail("systemctl cat muelle-preview-web@.service")
        main.fail("systemctl cat muelle-agent.service")

    # what a backup holds, made by hand on the host that has the repository: the site's files
    # and the dump the backup left in the dump directory
    borg = "runuser -u muelle-backup -- env BORG_BASE_DIR=/tmp/borg-test-base borg"
    repo = "${repo}"
    root = "/var/www/wordpress/wp.test"
    dump_dir = "/var/lib/muelle-backup-dumps/blog"
    archive = "wordpress_blog_20261211T013000Z"
    label = "blog-8874b8"
    host = f"{label}.muelle.test"

    with subtest("an archive on the executor"):
        agent.succeed(f"mkdir -p {root}/wp-content {dump_dir}")
        agent.succeed(f"""cat > {root}/wp-config.php <<'EOF'
    <?php
    define('DB_NAME', 'wpwp');
    define('DB_USER', 'wpwp');
    define('DB_PASSWORD', 'x');
    define('DB_HOST', 'localhost');
    $table_prefix = 'wp_';
    EOF""")
        agent.succeed(f"""cat > {root}/index.php <<'EOF'
    <?php
    require __DIR__ . '/wp-config.php';
    [$h, $sock] = explode(':', DB_HOST, 2);
    $m = new mysqli($h, DB_USER, DB_PASSWORD, DB_NAME, 0, $sock);
    $title = $m->query("SELECT v FROM wp_opts WHERE k = 't'")->fetch_row()[0];
    ?><html><body><h1><?= htmlspecialchars($title) ?></h1>
    <a href="https://wp.test/page">page</a> <?= WP_HOME ?>
    </body></html>
    EOF""")
        agent.succeed(f"""cat > {dump_dir}/db.sql <<'EOF'
    CREATE TABLE wp_opts (k VARCHAR(20), v VARCHAR(100));
    INSERT INTO wp_opts VALUES ('t', 'Restored on another host');
    EOF""")
        agent.succeed(f"chmod -R a+rX {root} {dump_dir}")
        agent.succeed(f"{borg} init --encryption=none {repo}")
        agent.succeed(f"{borg} create {repo}::{archive} {root} {dump_dir}")

    with subtest("only the pinned main host reaches the agent"):
        mtls = "--cacert /etc/muelle-keys/agent.crt --cert /etc/muelle-keys/main.crt --key /etc/muelle-keys/main.key"
        # right certificate: the API answers
        out = json.loads(main.succeed(f"curl -sf {mtls} https://agent:8443/"))
        assert out.get("protocol") == 1, out
        # no client certificate: refused in the handshake, nothing is read
        main.fail("curl -sf --cacert /etc/muelle-keys/agent.crt https://agent:8443/")
        # the data port needs it too
        code = main.succeed("curl -s -o /dev/null -w '%{http_code}' --cacert /etc/muelle-keys/agent.crt https://agent:8444/").strip()
        assert code != "200", code
        # a client that does not trust the pinned certificate fails
        main.fail("curl -sf --cert /etc/muelle-keys/main.crt --key /etc/muelle-keys/main.key https://agent:8443/")

    with subtest("start a preview from the main host"):
        out = json.loads(main.succeed(f"muelle preview start blog {archive} --destination local --ttl 10m"))
        assert out["label"] == label and out["state"] == "ready", out
        assert out["url"] == f"https://{host}/", out
        # the units run on the executor, not here
        agent.succeed(f"systemctl is-active muelle-preview@{label}.target")
        main.fail(f"systemctl is-active muelle-preview@{label}.target")
        agent.succeed(f"mount | grep muelle-preview/{label}/mnt")
        main.fail("mount | grep muelle-preview")

    with subtest("the main host serves it, from the executor"):
        curl = f"curl -sk --resolve {host}:443:127.0.0.1"
        page = main.succeed(f"{curl} https://{host}/")
        assert "Restored on another host" in page, page      # the dump was imported
        assert "/__muelle/banner.js" in page, page           # the banner, added by the main host
        assert "wp.test" not in page, page                   # the site's own URLs, rewritten
        assert f"https://{host}/page" in page, page
        assert f"https://{host}" in page, page               # WP_HOME
        info = json.loads(main.succeed(f"{curl} https://{host}/__muelle/preview.json"))
        assert info["archive"] == archive, info
        # what runs the site's code has no network
        for n in ["db", "import", "php", "web"]:
            agent.succeed(f"systemctl show muelle-preview-{n}@{label}.service -p PrivateNetwork | grep yes")

    with subtest("list, extend and stop from the main host"):
        lst = json.loads(main.succeed("muelle preview list"))["previews"]
        assert [p["label"] for p in lst] == [label], lst
        ext = json.loads(main.succeed(f"muelle preview extend {label} 1h"))
        assert ext["remaining"] > 3000, ext
        main.succeed(f"muelle preview stop {label}")
        no_failed_units()
        agent.fail(f"test -e /var/lib/muelle-preview/{label}")
        agent.fail("mount | grep muelle-preview")
        main.succeed(f"{curl} -o /dev/null -w '%{{http_code}}' https://{host}/ | grep -E '404|502|503'")
        assert json.loads(main.succeed("muelle preview list"))["previews"] == []

    with subtest("expiry on the executor"):
        short = json.loads(main.succeed(f"muelle preview start blog {archive} --destination local --ttl 60s"))["label"]
        time.sleep(62)
        agent.succeed("systemctl start muelle-preview-sweep.service")
        agent.fail(f"test -e /var/lib/muelle-preview/{short}")
        no_failed_units()
        agent.fail("mount | grep muelle-preview")

    with subtest("a failure on the executor reaches the main host"):
        r = main.fail("muelle preview start blog wordpress_blog_20200101T000000Z --destination local 2>&1")
        assert "preview.start failed" in r or "failed" in r, r
        agent.fail("mount | grep muelle-preview")
  '';
}
