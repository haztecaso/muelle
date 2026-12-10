# Alternativas NixOS para tipos de sitio, previews y checks/calidad de muelle

Estado de la investigación: diciembre de 2026. Sin datos de operador. Priorizo fuentes primarias (nixpkgs, documentación oficial, repositorios) y marco las comparativas secundarias como tales. Nota metodológica: las referencias a archivos de muelle son rutas relativas del repositorio (`docs/...`, `nix/...`), no URLs externas.

## 1. ¿Qué módulos de nixpkgs cubren WordPress, PHP-FPM, MariaDB, wp-cli y caché, y podrían reemplazar la declaración de muelle?

### Takeaway

Existe y está mantenido `services.wordpress` en nixpkgs (`nixos/modules/services/web-apps/wordpress.nix`), con `services.phpfpm` y `services.mysql` debajo, pero su modelo es **declarativo e inmutable** (plugins/themas como derivaciones, Nix store de solo lectura, actualizaciones automáticas desactivadas, un único usuario `wordpress` para todos los sitios): cubre el stack, no el registro, inventario, slots, backups ni checks de muelle. Es un buen **complemento/adaptador de componentes**, no un reemplazo del módulo de muelle; para sitios mutables gestionados en wp-admin/wp-cli, el enfoque actual de muelle (usuario, pool, BD y vhost por sitio) resuelve cosas que el módulo de nixpkgs excluye explícitamente. La alternativa de terceros `wordpress-nix` (Bedrock + Composer + FrankenPHP) es la opción más cercana para la futura ruta "WordPress desplegado desde CI", pero añade un flake externo y un modelo de sitio distinto.

### Cited Findings

- `services.wordpress` está en nixpkgs y declara por sitio: `package`, `themes`, `plugins`, `languages`, `uploadsDir`, `fontsDir`, `database.*`, `virtualHost`, `poolConfig`, `settings` y `extraConfig`; el servidor se elige con `services.wordpress.webserver` ∈ `httpd` (default), `nginx`, `caddy` — [nixpkgs, wordpress.nix (raw)](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix).
- El mismo módulo fija `DISALLOW_FILE_EDIT = true` y `AUTOMATIC_UPDATER_DISABLED = true` porque "WordPress is installed onto a read-only file system"; plugins/themas se copian al Nix store desde derivaciones, y solo `uploads`/`fonts` se symlinkan a `/var/lib/wordpress/<host>` — [nixpkgs, wordpress.nix (raw)](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix).
- El módulo usa un único usuario de sistema `wordpress` para todos los sitios, crea un pool `phpfpm-wordpress-<host>` por sitio, y si `database.createLocally = true` exige que `database.user == "wordpress"` y que no haya `passwordFile`; crea BD/usuario vía `services.mysql.ensureDatabases`/`ensureUsers` con `pkgs.mariadb` por defecto — [nixpkgs, wordpress.nix (raw)](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix).
- Hay una unidad `wordpress-migrate-database-<host>` que ejecuta `wp-cli core update-db` cuando cambia la versión del paquete; wp-cli es por tanto parte del módulo, no un añadido de muelle — [nixpkgs, wordpress.nix (raw)](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix).
- La wiki oficial (última edición 28 mayo 2026) documenta limitaciones conocidas: `wp-content` y sus directorios no son escribibles (issues #150951, #210895), faltan traducciones para themes/plugins, y **"Plugins and themes are managed by the NixOS module. Manually updating or installing them through the WordPress web interface is not supported at the moment"** — [NixOS Wiki, WordPress](https://wiki.nixos.org/wiki/Wordpress).
- `services.phpfpm.pools.<name>` es el módulo estándar para pools (user, group, `settings`, `phpEnv`, `phpPackage`); un pool = un proceso maestro, lo que el propio nixpkgs registra como issue #111570 — [nixpkgs, phpfpm/default.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/web-servers/phpfpm/default.nix); [issue #111570](https://github.com/NixOS/nixpkgs/issues/111570).
- `services.mysql` admite MariaDB (`package = pkgs.mariadb`, valor por defecto del módulo WordPress), `ensureDatabases`/`ensureUsers`, y `settings.mysqld` (el antiguo `bind`/`port` fueron removidos); hay una advisory de seguridad de 2026 para instalaciones con `mysql`/`percona-server`, no con MariaDB — [nixpkgs, mysql.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/databases/mysql.nix); [GHSA-6qxx-6rg8-c4p8](https://github.com/NixOS/nixpkgs/security/advisories/GHSA-6qxx-6rg8-c4p8).
- `pkgs.wp-cli` existe en nixpkgs y muelle ya lo usa: lo instala en el host y lo inyecta en el helper por sitio, con `WP_CLI_CACHE_DIR=/tmp/wp-cli-cache` — [`nix/modules/wordpress/default.nix`](../../nix/modules/wordpress/default.nix), [`docs/src/explanation/host-contract.md`](../../docs/src/explanation/host-contract.md).
- El módulo de nixpkgs **no ofrece** opciones de caché FastCGI ni de purge: el bloque nginx es `try_files` + `fastcgi_pass` + reglas de deny/expira, sin `fastcgi_cache`/`fastcgi_cache_purge` — [nixpkgs, wordpress.nix (raw)](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix).
- `fastcgi_cache` es nativo de nginx pero **no incluye purge**; el módulo `ngx_cache_purge` no viene en el nginx estándar y la documentación de EasyEngine recomienda compilarlo o usar `nginx-extras`; en WordPress el purgado se delega a plugins como Nginx Helper (rtCamp) o NPP, que además exponen comandos WP-CLI — [EasyEngine](https://easyengine.io/wordpress-nginx/tutorials/single-site/fastcgi-cache-with-purging); [rtcamp/nginx-helper](https://packagist.org/packages/rtcamp/nginx-helper); [NPP](https://github.com/psaux-it/nginx-fastcgi-cache-purge-and-preload).
- `wordpress-nix` (Avunu, MIT) ofrece un flake con `nixosModules.default` → `services.wordpress-nix`, dos modos de fuente (`state` para sitio mutable, `git` para sitio versionado), imagen OCI y dev shell; el sitio se scaffolda sobre Roots Bedrock + Composer (`roots/wordpress`, `wp-plugin/*`, `wp-theme/*`), con `wordpress-nix.toml`, CI, Dependabot y `nix flake check` con smoke test — [wordpress-nix KB](https://avunu.net/kb/nixos/wordpress-on-frankenphp-with-wordpress-nix); [Getting started](https://avunu.net/wordpress-nix/docs/getting-started/); [repositorio](https://github.com/Avunu/wordpress-nix).
- La documentación de muelle declara explícitamente que WordPress no se despliega desde CI, vive en `root`, se gestiona desde wp-admin o wp-cli, y que el módulo es experimental hasta separar nginx/php-fpm/MariaDB en componentes reutilizables — [`docs/src/guides/wordpress.md`](../../docs/src/guides/wordpress.md); [`docs/src/explanation/decisions/0001-decoupling.md`](../../docs/src/explanation/decisions/0001-decoupling.md).

### Inferences

- El módulo de nixpkgs y el de muelle no son sustitutos directos: resuelven el mismo stack con **supuestos de propiedad distintos**. nixpkgs posee los archivos (Nix store + `uploadsDir`); muelle solo posee el arrendamiento del vhost/pool/BD y deja WordPress y su contenido en un directorio mutable del usuario del sitio. Migrar de uno a otro rompería el flujo de updates en wp-admin y el helper sandboxed de muelle.
- Para la meta de ADR 0001 ("`webserver`, `runtime`, `database`, `files` como componentes con pasos de backup/restore/entorno efímero"), `services.phpfpm`, `services.mysql` y el propio `services.wordpress` son referencias útiles de nombres y límites, pero conviene **no importarlos como implementación** mientras el modelo de sitio mutable sea un requisito: `services.wordpress` impone un usuario global y BD local forzada que choca con `appName` por sitio y con la autenticación por socket de muelle.
- `wordpress-nix` encaja mejor con el roadmap de "WordPress desde CI" (#59/#60/#64) que con el WordPress actual de muelle: ya resuelve build reproducible, CI y promoción de `main`, pero introduce Composer/Bedrock/FrankenPHP, es decir un segundo adaptador, no una capa base tipo-agnóstica.
- La caché FastCGI es un buen ejemplo de "complementar": nixpkgs aporta el nginx, muelle aporta la política de caché y el endpoint de purge, y el plugin de WordPress (Nginx Helper/NPP) es el productor de eventos. No hay una opción de nixpkgs que reemplace esa política.

### Gaps

- No encontré un módulo de nixpkgs que exponga caché FastCGI con purge como opción, ni un paquete nginx de nixpkgs con `ngx_cache_purge` incluido verificado; la afirmación se apoya en documentación de terceros (EasyEngine).
- No pude consultar la página "Releases" de wordpress-nix (404 en las dos URLs probadas), así que desconozco si documenta rollback automático o solo despliegue de `main`.
- No verifiqué el estado de mantenimiento de `services.wordpress` más allá de que el archivo existe en `master` y la wiki está actualizada en mayo de 2026; no consulté el historial de commits ni la lista de mantenedores.

## 2. ¿Resuelven mejor que el helper de muelle WP-CLI, Trellis/Bedrock, WordOps, EasyEngine, wp-env, MainWP o VersionPress el inventario, updates, checksums y staging? ¿Encajan con NixOS?

### Takeaway

Para inventario y checksums, **WP-CLI es ya el estándar y muelle usa exactamente los comandos canónicos**; no hay herramienta que aporte un inventario mejor sin añadir un agente externo. El único hueco claro es `wp plugin verify-checksums --all` (muelle solo verifica checksums de core). Las demás herramientas resuelven otros problemas: Trellis/Bedrock y WordOps/EasyEngine son stacks de aprovisionamiento imperativos fuera de Nix; wp-env es entorno local de desarrollo; MainWP es un dashboard WP para flotas (activo en 2026) que podría complementar la UI pero no vive en Nix; VersionPress está inactivo/archivado desde 2020.

### Cited Findings

- La documentación oficial de WordPress para hosting recomienda `wp --info`, `wp core version --extra`, `wp core verify-checksums` y `wp plugin verify-checksums --all`, y aclara que los checksums de plugins solo están disponibles para plugins alojados en wordpress.org — [WordPress hosting-handbook, wp-cli.md](https://github.com/WordPress/hosting-handbook/blob/main/wp-cli.md).
- Los commandos para inventario y actualización segura son `wp core version`, `wp core check-update`, `wp plugin list --update=available --format=csv`, `wp theme list`, `wp plugin update --all --dry-run`, `wp db export`, `wp core update`, `wp core update-db` — [InspectWP](https://inspectwp.com/en/knowledge-base/what-is-wp-cli); [Plugin Management (GitHub)](https://github.com/armourinfosec/Secure-WordPress-Administration/blob/main/WP-CLI/Plugin-Management.md).
- muelle ya reporta core (`version`, `updates` de `wp core check-update`), plugins/themas (`status`, `version`, `update`, `update_version`), tamaño de BD y root, y `wp core verify-checksums`, todo vía helper sandboxed, cacheado en `/var/lib/muelle/inventory/<site>.json` — [`docs/src/reference/files.md`](../../docs/src/reference/files.md); [`docs/src/guides/wordpress.md`](../../docs/src/guides/wordpress.md).
- Trellis (Roots) aprovisiona servidores LEMP con Ansible (Ubuntu 24.04, Nginx + PHP 8.3 + MariaDB, Let's Encrypt, deploys zero-downtime) y archivos YAML de configuración (`group_vars/.../wordpress_sites.yml`), no Nix — [roots.io/trellis](https://roots.io/trellis).
- WordOps se describe a sí mismo como un "toolset" para administrar WordPress, Nginx, PHP y MySQL, forked de EasyEngine v3; herramientas comparables (EasyEngine, Webinoly, SlickStack) se presentan como CLIs que instalan y configuran el stack sobre Ubuntu/Debian — [wordops.net](https://wordops.net); [comparativa EasyInstall](https://easyinstall.site/compare) (secundaria).
- `wp-env` (@wordpress/env) es para desarrollo local de plugins/themas: por defecto usa Docker + Node, con runtimes experimentales Playground (WASM) y PHP (servidor built-in + SQLite); soporta `.wp-env.json`, mapeos, Xdebug, PHPUnit y `wp-env run cli wp ...`, pero no es un gestor de sitios en producción — [@wordpress/env](https://developer.wordpress.org/block-editor/reference-guides/packages/packages-env/).
- MainWP sigue activo en 2026: 29 releases del Dashboard y 15 del Child plugin en 2025, v6.0 y v6.1 early releases en 2026, con foco en dashboard self-hosted para múltiples sitios y extensiones (Patchstack, uptime, reportes) — [MainWP 2025 in review](https://mainwp.com?p=1322271); [MainWP 6.1 early release](https://mainwp.com/mainwp-early-release-extension-may-19-2026).
- VersionPress ofrecía historial tipo Git, `wp vp clone --name=staging`, `wp vp pull --from=staging` y rollback de DB, pero el repositorio dice explícitamente "Please note that VersionPress is not actively developed" y el issue #1481 confirma archivado desde 06/2020 y no recomendado para producción — [versionpress/versionpress](https://github.com/versionpress/versionpress); [issue #1481](https://github.com/versionpress/versionpress/issues/1481).
- wordpress-nix sustituye wp-admin como canal de cambios por Composer + Nix: dependencias con `composer.lock`, `nix/vendor-hash`, PRs agrupados de Dependabot que se relockean, chequean y auto-mergean, y el clúster despliega `main` — [Getting started](https://avunu.net/wordpress-nix/docs/getting-started/).

### Inferences

- El helper de muelle ya es, en esencia, un "adaptador WP-CLI" con sandbox y autorización por socket (grupo `muelle`), con el inventario separado del ejecutor. Ninguna de las herramientas listadas ofrece esa combinación dentro de una configuración NixOS.
- Ampliar el inventario con `wp plugin verify-checksums --all` y `wp theme` equivalente es de bajo coste y usa la misma dependencia; MainWP/resolverlo vía dashboard añadiría un plugin hijo por sitio y una BD propia, rompiendo el principio de que la configuración vive en Nix.
- Staging de WordPress con datos reales sigue siendo un problema sin resolver por estas herramientas en modo self-hosted/Nix: Trellis y WordOps crean entornos de servidor, no copias consistentes archivos+BD con TTL; wp-env parte de una BD nueva; VersionPress hacía algo parecido pero está muerto. Esto refuerza el roadmap #59 (previews desde backups) y #60 (restore) de muelle.
- wordpress-nix es la única alternativa que genuinely integra updates automáticos con CI y Nix, pero exige adoptar el modelo Bedrock/Composer (archivos versionados) — incompatible con el WordPress mutable actual de muelle sin un segundo adaptador explícito.

### Gaps

- No hay fuente primaria que confirme estado de mantenimiento de EasyEngine (vs. WordOps) en 2026; solo comparativas de terceros.
- No se verificó si MainWP expone API/CLI headless suficiente para integrarlo como proveedor de inventario sin UI; la documentación consultada es de producto/marketing.
- No encontré una herramienta self-hosted madura que haga staging de WordPress con copia de BD+archivos, verificación y rollback **y** que sea configurable con módulos NixOS.

## 3. Entornos de preview/review apps frente al esquema de slots de muelle

### Takeaway

El esquema de muelle (slots `prod`/`next`/`preview`, URL por hash de sitio+branch+sha, TTL de 30 días, prune, teardown y gate) ya cubre funcionalmente lo que los PaaS ofrecen como "review apps". La diferencia está en el **dueño del runtime**: Coolify/Dokku/CapRover gestionan contenedores, proxy, DNS y secrets fuera de Nix y con su propia UI/API; `roost` es el substituto más cercano en espíritu (Forge-agnóstico, TTL + reaper, Caddy con authorize hook), pero tampoco guarda la configuración en Nix. Conviene tomar prestadas ideas (reaper independiente del webhook, OIDC por repo, wildcard ACME, autorización de certificado) sin adoptar el PaaS.

### Cited Findings

- muelle publica `prod`, `next` y previews en `https://<hash>-<site>.<domain>` (hash de site+branch+sha), con `previewApex` opcional para URLs bonitas, `previewTtlDays = 30` por sitio, `muelle-prune.timer`, `muelle teardown <site> <branch>` y `muelle rm <site> <slot>` — [`docs/src/guides/environments.md`](../../docs/src/guides/environments.md); [`docs/src/guides/operating.md`](../../docs/src/guides/operating.md); [`docs/src/reference/files.md`](../../docs/src/reference/files.md).
- Los previews son same-site con el listing y por eso muelle los gatea; la configuración de gate, certificados y DNS forma parte del host contract — [`docs/src/explanation/security.md`](../../docs/src/explanation/security.md); [`docs/src/explanation/host-contract.md`](../../docs/src/explanation/host-contract.md).
- Dokku implementa review apps mediante `dokku apps:clone` / `apps:destroy` desde una GitHub Action; la acción crea o reutiliza la app y hace push del commit, y soporta `bin/ci-pre-deploy`; hay ejemplos con URL por rama (`${BRANCH}.dokku.example`) y provisión de PostgreSQL/MySQL/Redis, entre otros — [GitHub Marketplace: Dokku](https://github.com/marketplace/actions/dokku); [create-your-own-heroku-review-apps-with-dokku](https://github.com/istarkov/create-your-own-heroku-review-apps-with-dokku); [dokku-deploy-system](https://github.com/signalwire-demos/dokku-deploy-system).
- Coolify: cada PR se despliega como contenedor separado con su propio dominio y variables; la plantilla por defecto es `{{pr_id}}.{{domain}}` (acepta `{{random}}`), comentar en el PR requiere GitHub App, y **Coolify elimina el preview automáticamente cuando el PR se cierra o mergea** — [Coolify, Preview deployments](https://coolify.io/docs/applications/deployments/preview-deployments); [Coolify, GitHub Preview Deployments](https://coolify.io/docs/applications/sources/github/preview-deploy).
- En la documentación de Coolify aparecen GitHub, GitLab, Bitbucket y Gitea como fuentes, pero no se documenta un TTL por preview distinto del cierre del PR — [Coolify, Netlify alternative](https://coolify.io/netlify-alternative) (gap: verificado solo por ausencia en la documentación).
- CapRover no ofrece previews nativos según comparativas; se pueden montar con una GitHub Action de setup/cleanup que crea y borra la app por PR — [caprover-github-action](https://github.com/etienne-dldc/caprover-github-action); [MassiveGRID, Dokploy vs CapRover](https://massivegrid.com/blog/dokploy-vs-caprover) (secundaria).
- `roost` es un par de binarios (`roostd` daemon + `roost` cliente) con `deploy`/`destroy`/`list`, API local en `127.0.0.1:7420`, Caddy decide si emite certificado preguntando al daemon (authorize hook), TTL con reaper independiente del webhook (`--ttl 168h`), límites `ROOST_MAX_PREVIEWS`, `ROOST_MAX_TTL`, memoria/CPU/PIDs y registro OIDC que restringe el token al `repository` claim; admite contenido estático o contenedores — [roost: Forge-agnostic self-hosted preview environments](https://pat-s.me/roost-ephemeral-preview-environments).
- roost incluye un ejemplo explícito de workflow de **Forgejo Actions** con `pull_request` (`opened/synchronize/reopened/closed`) y dos jobs deploy/destroy — [roost](https://pat-s.me/roost-ephemeral-preview-environments).
- Caddy puede emitir certificado por host "on demand" en el primer request (tensión de decenas de segundos) o usar un wildcard DNS-01 gestionado de antemano, con módulos `caddy-dns` externos (`xcaddy build --with ...`) — [roost](https://pat-s.me/roost-ephemeral-preview-environments); [Urhoba, preview environments](https://www.urhoba.net/en/post/github-actions-cicd-preview-environments-for-pull-requests).
- Traefik es el proxy usado por parte del ecosistema PaaS (Coolify/Dokploy) junto a Let's Encrypt; muelle en cambio usa nginx + `security.acme`, una suposición ya escrita en su host contract — [comparativa Coolify/Dokku/CapRover](https://www.buildmvpfast.com/blog/coolify-vs-dokku-vs-caprover-self-hosted-paas-production-2026) (secundaria); [host contract de muelle](../../docs/src/explanation/host-contract.md).
- ADR 0001 de muelle señala a Forgejo como "el segundo adaptador" previsto para la fuente de CI, hoy acoplada a GitHub — [`docs/src/explanation/decisions/0001-decoupling.md`](../../docs/src/explanation/decisions/0001-decoupling.md).

### Inferences

- muelle ya hace lo que Dokku/Coolify venden como review apps, con dos ventajas: la configuración vive en Nix y la autorización del gate es parte del módulo. Cambiar a un PaaS implicaría mover la política fuera del flake y, además, adoptar contenedores (muelle sirve slots desde sistema de archivos y symlinks).
- La idea más exportable de `roost` es el **reaper independiente del webhook de cierre**: muelle depende hoy de un job `teardown` del workflow y del timer `prune`; un reaper con TTL duro reduce fugas cuando falla el webhook. También lo es el authorize hook de Caddy para no emitir certificados para subdominios arbitrarios (muelle usa un cert wildcard `previewApex`, así que el problema es distinto pero_análogo).
- Coolify resuelve bien el "quién crea/borra el preview" pero no el "qué datos tiene el preview": sigue haciendo falta sembrar BD (aquí entra el roadmap #59: previews desde backups).
- Para Forgejo, la integración no requiere un PaaS: basta un binario/cli al que el workflow llame; esto encaja con el ADR (Forgejo como segundo adaptador del CI, no del receptor).

### Gaps

- No encontré módulos NixOS oficiales para Dokku, Coolify, CapRover ni roost; la búsqueda solo devolvió módulos de servicios individuales. No descarto flakes de la comunidad.
- No verificado el comportamiento de TTL en Dokku/CapRover más allá de la limpieza manual por GitHub Action.

## 4. Checks y calidad: Lighthouse CI, Playwright, lychee, visual regression, Gatus, Healthchecks, smoke

### Takeaway

La mayoría de las piezas existen como **paquetes o módulos NixOS** y deben **complementar** el framework de muelle: Playwright y lychee están en nixpkgs (lychee ya se usa para los docs), Lighthouse CI se integra sobre todo en CI (no encontré módulo NixOS confirmado), Gatus tiene módulo nativo `services.gatus` para monitors externos y healthchecks/healthchecks.io cubre el dead-man switch. Lo que ninguno aporta es la **orquestación por contexto** (update/change/scheduled/manual), el almacenamiento de resultados por slot y la aceptación de baseline visual; eso sigue siendo construcción propia de muelle (#61/#62).

### Cited Findings

- Lighthouse CI es "a suite of tools for using Lighthouse during continuous integration", con ejemplos para distintos proveedores de CI y GitHub Actions — [web.dev, Performance monitoring with Lighthouse CI](https://web.dev/articles/lighthouse-ci); [GoogleChrome/lighthouse-ci](https://github.com/GoogleChrome/lighthouse-ci).
- En nixpkgs hay un PR de octubre de 2025 para `nebula-lighthouse-service: init at 2.0.0` (un servicio para recibir datos de Lighthouse), pero no aparece un módulo `services.lighthouse` ni un paquete `lighthouse-ci` confirmado en la documentación consultada — [NixOS/nixpkgs PR #454855](https://github.com/NixOS/nixpkgs/pull/454855) (gap).
- Playwright está empaquetado en nixpkgs: `playwright-driver.browsers` y `playwright-test`, con `PLAYWRIGHT_BROWSERS_PATH` apuntando al link farm del store; `npx playwright install` no funciona en NixOS y la wiki recomienda los paquetes de nixpkgs — [NixOS Wiki, Playwright](https://wiki.nixos.org/wiki/Playwright); [nixpkgs, playwright/driver.nix](https://github.com/NixOS/nixpkgs/blob/master/pkgs/development/web/playwright/driver.nix).
- lychee está en nixpkgs (`lychee` 0.24.x en canales 26.05/26.11 según Repology) y nixpkgs ofrece el tester `pkgs.testers.lycheeLinkCheck` para verificar enlaces de un sitio empaquetado — [lycheeverse/lychee](https://github.com/lycheeverse/lychee); [Nixpkgs manual, lycheeLinkCheck](https://nixos.org/nixpkgs/manual); [Repology](https://repology.org/project/lychee-link-checker/versions).
- muelle ya usa lychee en `nix flake check` para los enlaces internos de los docs (modo offline) — [`docs/src/development.md`](../../docs/src/development.md).
- Para visual regression, Playwright trae `toHaveScreenshot` con baselines locales; Loki está enfocado en Storybook; BackstopJS es page-level pero aparece como "dormant" (último release sep 2024); Lost Pixel fue archivado en abril de 2026 tras unirse su equipo a Figma; Percy y Chromatic son SaaS (Chromatic del equipo de Storybook, con UI de revisión) — [UI Verify, open source visual regression 2026](https://uiverify.ai/blog/open-source-visual-regression-testing-tools); [Cloudzy, Argos vs Lost Pixel vs BackstopJS](https://cloudzy.com/blog/argos-vs-lost-pixel-vs-backstopjs-compared); [Percy vs Chromatic vs Applitools vs Lost Pixel](https://www.visual-regression-testing.dev/percy-vs-chromatic-vs-applitools-vs-lost-pixel).
- Gatus tiene módulo NixOS nativo: `services.gatus.package` y `services.gatus.settings` (submódulo YAML abierto) declarados en `nixos/modules/services/monitoring/gatus.nix`, con ejemplos de endpoints, intervalos y condiciones (`[STATUS] == 200`, `[RESPONSE_TIME] < 300`) — [MyNixOS, services.gatus.package](https://mynixos.com/nixpkgs/option/services.gatus.package); [MyNixOS, services.gatus.settings](https://mynixos.com/nixpkgs/option/services.gatus.settings).
- Healthchecks (healthchecks.io / self-hosted) es un dead-man switch que espera heartbeats periódicos de cron/jobs y alerta si faltan; `nixos-healthchecks` permite escribir checks como opciones NixOS y ejecutarlos con `nix run .#healthchecks` — [parithosh.com, NixOS homelab](https://parithosh.com/2026-09-02-what-came-after-kubernetes-nixos); [mrVanDalo/nixos-healthchecks](https://github.com/mrVanDalo/nixos-healthchecks).
- muelle ya ejecuta smoke tests en CI: pytest, un smoke test de la composite action y `nix flake check` con el VM test NixOS en runner con KVM — [`docs/src/development.md`](../../docs/src/development.md).
- La UI en diseño de muelle contempla checks con contexto (update/change/scheduled/manual), diff visual con "aceptar como baseline" y métricas de Umami/caché (dato del enunciado de la tarea; no verificado en el repositorio).

### Inferences

- La división natural es: **Lighthouse/Playwright/lychee producen evidencia; muelle decide cuándo, dónde y qué hacer con ella** (bloquear promoción, guardar por slot, pedir aceptación de baseline). Los ejecutores pueden ser paquetes del flake (`pkgs.playwright-test`, `pkgs.lychee`), manteniendo la configuración en Nix y el estado en `/var/lib/muelle`.
- Gatus complementa pero no reemplaza los smoke tests de muelle: Gatus sondea periódicamente endpoints ya desplegados; el check de muelle (#61) debe ejecutarse **antes** de promover un slot y con el contexto del cambio.
- Healthchecks/nixos-healthchecks encaja con la parte de "scheduled" y con la frescura de backups/inventario (muelle ya tiene timers y archivos de estado); es un complemento de observabilidad, no del motor de checks.
- En visual regression, Playwright `toHaveScreenshot` es la única opción autoalojada y sin dependencia de un proyecto muerto; pero la aceptación de baseline como acción de usuario (botón en UI) debe construirse en muelle, porque ninguna herramienta self-hosted ofrece ese flujo acoplado a slots.
- Lighthouse CI conviene tratarlo como una dependencia a empaquetar en el flake (npm/node) o como acción de CI, no como módulo del host: el hueco de paquete/módulo en nixpkgs no está confirmado.

### Gaps

- No confirmé la existencia de `pkgs.lighthouse` o `pkgs.lighthouse-ci` en el nixpkgs actual; el único rastro es un PR para `nebula-lighthouse-service`.
- No verifiqué la compatibilidad de versiones entre `playwright-test` de nixpkgs y el cliente npm (la wiki advierte que deben coincidir; un artículo señala que en la práctica puede funcionar con desajustes) — [NixOS Wiki](https://wiki.nixos.org/wiki/Playwright); [simonshine.dk](https://simonshine.dk/articles/agentic-playwright-testing-with-nix).
- No hay fuente primera mano de la UI en diseño de muelle; el contexto de pestañas/checks/diff se toma del enunciado.

## 5. Actualizaciones automáticas con rollback: ¿hay herramientas maduras con staging + verificación + rollback?

### Takeaway

Existen piezas parciales: WordPress core (desde 6.6) revierte automáticamente updates de plugins que causan un fatal en la homepage, WP-CLI permite downgrades y WordPress ofrece auto-updates granulares, y el ecosistema SaaS (Kinsta, Cloudways) añade verificación visual y rollback desde backup. **No encontré una herramienta self-hosted/NixOS madura que combine staging desde backup + verificación funcional/visual + rollback atómico de archivos y BD**; ahí el espacio para muelle (#60/#64/#13) sigue abierto.

### Cited Findings

- Desde WordPress 6.6, un auto-update de plugin que produce un PHP fatal en la homepage se revierte automáticamente: core hace un loopback a la homepage, detecta el error, restaura el plugin desde el backup temporal y envía correo al admin — [benryan.com.au](https://benryan.com.au/blog/wordpress-automatic-update-rollback); [dealinweb.com](https://dealinweb.com/wordpress-auto-update-problems). (Fuente secundaria; la propuesta original está en make.wordpress.org, no consultada.)
- Ese mecanismo **solo cubre plugins en auto-update y solo un fatal en la homepage**: no detecta layout roto, formularios/pagos fallidos, errores en páginas internas ni cambios en la BD; tampoco cubre themes ni core — [FatLab](https://fatlabwebsupport.com/blog/website-maintenance/wordpress-auto-updates); [Diffy](https://diffy.website/blog/test-wordpress-plugin-updates); [benryan.com.au](https://benryan.com.au/blog/wordpress-automatic-update-rollback).
- El rollback manual de plugins se hace con WP Rollback, con un ZIP antiguo o con `wp plugin install <slug> --version=<x.y.z> --force`, y requiere backup previo porque los cambios de BD no se deshacen con archivos — [MyKavo](https://mykavo.app/blog/rollback-wordpress-plugin); [UpTime Web Hosting](https://uptimewebhosting.com.au/hints-and-tips/rollback-wordpress-plugin-update).
- Las soluciones que sí verifican antes/after (homepage + páginas del sitemap o screenshots en staging) y hacen rollback desde backup son de hosting gestionado: Kinsta Automatic Updates y Cloudways SafeUpdates, con precio por entorno/aplicación — [Diffy](https://diffy.website/blog/test-wordpress-plugin-updates).
- wordpress-nix automatiza updates de dependencias con Dependabot + CI (relock, `nix flake check`, auto-merge) y despliega `main` en el clúster, pero el documento de releases no fue accesible, así que no se confirmó un flujo de rollback — [Getting started](https://avunu.net/wordpress-nix/docs/getting-started/) (gap).
- NixOS tiene generaciones del sistema y `nixos-rebuild --rollback`, pero eso revierte configuración del sistema, no datos mutables bajo `/var/lib` ( WordPress en `root`, BD, uploads) — inferencia basada en el modelo de generaciones de NixOS, documentado en el manual de NixOS (no consultado en detalle) — [NixOS manual](https://nixos.org/manual/nixos/stable/).
- muelle ya tiene backups (borg) con inventory y una opción de maintenance mode para WordPress, y el roadmap incluye previews desde backups, restore y promote/rollback — [`docs/src/guides/backups.md`](../../docs/src/guides/backups.md); [`nix/modules/wordpress/default.nix`](../../nix/modules/wordpress/default.nix); [`docs/src/explanation/decisions/0001-decoupling.md`](../../docs/src/explanation/decisions/0001-decoupling.md).

### Inferences

- El rollback nativo de WordPress es un safety net de último recurso, no una estrategia de actualizaciones: no valida lo que muelle quiere validar (#61/#62). No debería sustituir al pipeline staging → checks → promote de muelle.
- La combinación viable para muelle es: snapshot (backup existente) → entorno efímero desde backup (#59/#60) → checks (#61/#62) → promote (#13) → rollback restaurando archivos **y** BD como una sola unidad. Esto es consistente con ADR 0001: el dump de BD ya es un paso separable y `mount`/`extract` de borg están previstos.
- Para WordPress específicamente, se puede apalancar WP-CLI (`--dry-run`, `verify-checksums`, `db export`) dentro del helper; para apps estáticas, el propio modelo de releases con symlinks ya es rollback.

### Gaps

- No se consultó la fuente primaria de make.wordpress.org sobre el rollback de 6.6 (las conclusions provienen de varios artículos secundarios coincidentes).
- No hay evidencia de una herramienta autoalojada que haga rollback atómico archivos+BD con verificación visual; la búsqueda solo devolvió plugins de downgrade y servicios SaaS.

## 6. Veredicto por subsistema: reemplazar, complementar o construir propio

### Takeaway

Ningún subsistema debe **reemplazarse** por completo: el valor de muelle es la configuración en Nix + el registro tipo-agnóstico + el estado por slot. La regla práctica es: usar paquetes/módulos de nixpkgs como adaptadores de bajo nivel, importar ideas de los PaaS y construir propio solo la orquestación y la UX que nadie más ofrece.

### Cited Findings

| Subsistema | Veredicto | Base (fuentes) |
|---|---|---|
| Declaración vhost nginx / pool php-fpm / BD MariaDB por sitio | **Complementar** (no reemplazar). `services.wordpress`, `services.phpfpm`, `services.mysql` son referencias de límites, pero su modelo inmutable/usuario único choca con `appName` por sitio y con `root` mutable | [nixpkgs wordpress.nix](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix); [wiki](https://wiki.nixos.org/wiki/Wordpress); [ADR 0001](../../docs/src/explanation/decisions/0001-decoupling.md) |
| wp-cli e inventario (core/plugins/themas/checksums/tamaños) | **Complementar**: WP-CLI ya es el estándar; añadir `wp plugin verify-checksums --all`; no adoptar MainWP como fuente | [WordPress hosting-handbook](https://github.com/WordPress/hosting-handbook/blob/main/wp-cli.md); [reference/files.md](../../docs/src/reference/files.md) |
| Caché FastCGI y purge | **No aplica reemplazo**: nixpkgs no expone la opción; mantener la política de muelle + plugin Nginx Helper/NPP como productor de eventos | [wordpress.nix](https://raw.githubusercontent.com/NixOS/nixpkgs/master/nixos/modules/services/web-apps/wordpress.nix); [EasyEngine](https://easyengine.io/wordpress-nginx/tutorials/single-site/fastcgi-cache-with-purging); [NPP](https://github.com/psaux-it/nginx-fastcgi-cache-purge-and-preload) |
| WordPress "desde CI" / GitOps | **Complementar como segundo adaptador**: wordpress-nix es la opción Nix más completa (Bedrock+Composer, CI, Dependabot), pero no núcleo tipo-agnóstico | [wordpress-nix](https://github.com/Avunu/wordpress-nix); [getting started](https://avunu.net/wordpress-nix/docs/getting-started/) |
| Gestión de flotas WordPress (MainWP) | **No aplica** al núcleo; podría ser una vista añadida, pero su configuración no vive en Nix | [MainWP](https://mainwp.com?p=1322271) |
| VersionPress (historial/rollback vía Git) | **No aplica**: inactivo desde 2020, no producción | [repo](https://github.com/versionpress/versionpress); [#1481](https://github.com/versionpress/versionpress/issues/1481) |
| wp-env / Trellis / WordOps / EasyEngine | **No aplica** para servidor: wp-env es local; Trellis/WordOps/EasyEngine aprovisionan fuera de Nix | [@wordpress/env](https://developer.wordpress.org/block-editor/reference-guides/packages/packages-env/); [Trellis](https://roots.io/trellis); [WordOps](https://wordops.net) |
| Previews por commit con TTL | **Complementar / robar ideas**: roost (reaper + OIDC + authorize hook), Coolify (dominio y env por PR, borrado al cerrar); no adoptar el PaaS porque mueve la configuración fuera de Nix | [roost](https://pat-s.me/roost-ephemeral-preview-environments); [Coolify docs](https://coolify.io/docs/applications/deployments/preview-deployments); [environments.md](../../docs/src/guides/environments.md) |
| Dokku / CapRover | **No aplica** como reemplazo: requieren glue propio para review apps y su configuración está fuera de Nix | [Dokku action](https://github.com/marketplace/actions/dokku); [caprover-github-action](https://github.com/etienne-dldc/caprover-github-action) |
| Smoke / e2e | **Complementar**: Playwright desde nixpkgs (`playwright-driver.browsers`, `playwright-test`), ejecutado como check por slot | [NixOS Wiki](https://wiki.nixos.org/wiki/Playwright); [driver.nix](https://github.com/NixOS/nixpkgs/blob/master/pkgs/development/web/playwright/driver.nix) |
| Enlaces | **Complementar**: `pkgs.lychee` y `pkgs.testers.lycheeLinkCheck`; muelle ya lo usa en docs | [lychee](https://github.com/lycheeverse/lychee); [Nixpkgs manual](https://nixos.org/nixpkgs/manual) |
| Lighthouse / peso de página | **Complementar** como dependencia de CI/flake; no hay módulo NixOS confirmado | [web.dev](https://web.dev/articles/lighthouse-ci); [PR #454855](https://github.com/NixOS/nixpkgs/pull/454855) |
| Visual diff y "aceptar como baseline" | **Construir propio** la orquestación y la UX; usar Playwright `toHaveScreenshot` como motor; evitar Lost Pixel (archivado) y SaaS (Percy/Chromatic) si la config debe ser self-hosted/Nix | [UI Verify](https://uiverify.ai/blog/open-source-visual-regression-testing-tools); [Lost Pixel archived](https://cloudzy.com/blog/argos-vs-lost-pixel-vs-backstopjs-compared) |
| Monitoreo continuo / dead-man switch | **Complementar**: `services.gatus` (módulo nativo) y healthchecks/nixos-healthchecks para heartbeats; no sustituyen al check pre-promoción | [gatus options](https://mynixos.com/nixpkgs/option/services.gatus.settings); [nixos-healthchecks](https://github.com/mrVanDalo/nixos-healthchecks) |
| Auto-updates con staging + rollback | **Construir propio** apoyado en backups/borg y releases por symlink; WP 6.6 y WP Rollback son redes de seguridad limitadas, Kinsta/Cloudways son SaaS | [benryan](https://benryan.com.au/blog/wordpress-automatic-update-rollback); [MyKavo](https://mykavo.app/blog/rollback-wordpress-plugin); [Diffy](https://diffy.website/blog/test-wordpress-plugin-updates); [backups.md](../../docs/src/guides/backups.md) |

### Inferences

- La decisión coherente con ADR 0001 es seguir con "ports and adapters, un adaptador hasta que haga falta un segundo": nixpkgs aporta los adaptadores de componentes, `wordpress-nix` podría ser el segundo adaptador para WordPress versionado, Forgejo el segundo para CI, y muelle conserva el registro, el helper y el motor de checks.
- Ninguna herramienta externa reemplaza la exigencia de que la configuración siga viviendo en Nix: los PaaS y dashboards desplazan la política a YAML/UI/API propios.
- Riesgo a vigilar: adoptar `services.wordpress` de nixpkgs "porque existe" convertiría los sites de muelle en sitios inmutables con actualizaciones desactivadas, cambiando semánticamente el producto (y su semver) sin necesidad.

### Gaps

- No se validó el estado exacto de mantenimiento de todas las alternativas mediante actividad reciente de repositorios (solo se verificó explícitamente VersionPress, wordpress-nix docs, MainWP y la wiki de NixOS).
- Las comparativas de PaaS y visual regression son fuentes secundarias y pueden contener sesgo comercial; las decisiones arriba se apoyan en documentación oficial cuando estaba disponible.
