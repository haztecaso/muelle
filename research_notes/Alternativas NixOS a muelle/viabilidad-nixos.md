# Viabilidad de integrar herramientas externas en el stack NixOS de muelle (estado a 2026-12-10)

Notas de investigación para el informe. Todas las comprobaciones de árbol se hicieron contra la rama `nixos-26.11` (NixOS 26.11 "Zokor", publicada el 2026-12-03, [release notes](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)); 26.05 "Yarara" se publicó el 2026-05-30 ([blog NixOS](https://nixos.org/blog/announcements/2026/nixos-2605)). No se ha usado ningún dato del operador.

## 1. Qué herramientas ya tienen módulo NixOS mantenido (nixpkgs o flake)

### Takeaway

Casi todas las herramientas de la lista tienen **paquete en nixpkgs y, en su mayoría, módulo NixOS propio en `nixos-26.11`**. Las excepciones claras son Kopia, Drone y Lighthouse CI (paquete sí, módulo no). Esto reduce el coste de *consumirlas* desde un módulo propio, pero no el coste de *declararlas* dentro de muelle: cada módulo ajeno trae sus propias opciones, unidades y suposiciones de host.

### Cited Findings

Tabla (módulo = ruta verificada en el árbol `nixos-26.11`; versión y licencia = `pkgs/by-name/.../package.nix` de esa misma rama; "mantenimiento" = maintainer declarado en el módulo o señal objetiva de actividad, no una valoración subjetiva):

| Herramienta | Módulo en nixpkgs 26.11 | Estado / señal de mantenimiento | Licencia y versión en pkgs |
|---|---|---|---|
| adnanh/webhook | `services.webhook` — [`nixos/modules/services/networking/webhook.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/networking/webhook.nix) | Módulo presente; el soporte de socket UNIX/socket activation del paquete **no está expuesto** por el módulo: issue [#361568](https://github.com/NixOS/nixpkgs/issues/361568) abierto el 2024-12-03 y marcado `stale` el 2025-07-04 | MIT, 2.8.3 — [`pkgs/by-name/we/webhook/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/we/webhook/package.nix) |
| borgmatic | `services.borgmatic` — [`nixos/modules/services/backup/borgmatic.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/backup/borgmatic.nix) | Módulo presente; contiene opciones `settings` con aviso de migración a ámbito global | GPL-3.0+, 2.1.7 — [`pkgs/by-name/bo/borgmatic/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/bo/borgmatic/package.nix) |
| restic | `services.restic.backups.<name>` y `services.restic-rest-server` — [listado `services/backup`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services/backup?ref=nixos-26.11), [módulo](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/backup/restic.nix) | Módulo presente, 556 líneas; licencia no verificada en esta investigación | No verificada |
| kopia | **Sin módulo** en [listado `services/backup`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services/backup?ref=nixos-26.11) | Paquete activo | Apache-2.0, 0.23.1 — [`pkgs/by-name/ko/kopia/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/ko/kopia/package.nix) |
| Umami | `services.umami` — [`nixos/modules/services/web-apps/umami.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/web-apps/umami.nix) | Maintainer del módulo: `diogotcorreia` | MIT + CC-BY-4.0 (datos geocities), 7.10.1 — [`pkgs/by-name/um/umami/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/um/umami/package.nix) |
| Plausible | `services.plausible` — [`nixos/modules/services/web-apps/plausible.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/web-apps/plausible.nix) | El módulo declara `maintainers = [ ]` (sin maintainer asignado), aunque crea PostgreSQL/ClickHouse por opción | AGPL-3.0+, 3.2.2 — [`pkgs/by-name/pl/plausible/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/pl/plausible/package.nix) |
| Gatus | `services.gatus` — [`nixos/modules/services/monitoring/gatus.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/monitoring/gatus.nix) | Maintainer: `pizzapim`; módulo hardening (`DynamicUser`, `NoNewPrivileges`, `CAP_NET_RAW`) | Apache-2.0, 5.38.0 — [`pkgs/by-name/ga/gatus/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/ga/gatus/package.nix) |
| Uptime Kuma | `services.uptime-kuma` — [`nixos/modules/services/monitoring/uptime-kuma.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/monitoring/uptime-kuma.nix) | Maintainer: `julienmalka`; el módulo asume proxy inverso. Actualizaciones de versión frecuentes (p. ej. [PR #591624](https://github.com/NixOS/nixpkgs/pull/591624), 2.5.10 → 2.5.12). Existe además un módulo flake de terceros (Campground) que gestiona monitores desde Nix ([docs](https://usmcamp0811.gitlab.io/dotfiles/campground/modules/nixos/services/uptime-kuma/README.html)) | MIT, 2.5.13 — [`pkgs/by-name/up/uptime-kuma/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/up/uptime-kuma/package.nix) |
| ntfy | `services.ntfy-sh` — [`nixos/modules/services/misc/ntfy-sh.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/misc/ntfy-sh.nix) | Módulo con integración nginx propia (`cfg.nginx.enable` define un `services.nginx.virtualHosts`); hay un issue de 2024 sobre opciones de seguridad insuficientes [#294637](https://github.com/NixOS/nixpkgs/issues/294637) | Apache-2.0, 2.38.3 — [`pkgs/by-name/nt/ntfy-sh/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/nt/ntfy-sh/package.nix) |
| Gotify | `services.gotify-server` — [`nixos/modules/services/web-apps/gotify-server.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/web-apps/gotify-server.nix) | Maintainer: `DCsunset` | MIT, 3.1.1 — [`pkgs/by-name/go/gotify-server/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/go/gotify-server/package.nix) |
| Forgejo | `services.forgejo` — [`nixos/modules/services/misc/forgejo.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/misc/forgejo.nix); **`services.forgejo-runner` nuevo en 26.11** | Muy activo: 26.11 añade el runner y declara incompatible el antiguo `services.gitea-actions-runner` ([release notes](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)); versión 17.0.2 | Licencia no verificada en esta investigación; 17.0.2 — [`pkgs/by-name/fo/forgejo/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/fo/forgejo/package.nix) |
| Woodpecker | `services.woodpecker-server` y agent — [listado `services/continuous-integration`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services/continuous-integration?ref=nixos-26.11), [módulo](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/continuous-integration/woodpecker/server.nix) | Maintainer del módulo: `ambroisie`. La documentación oficial indica que el módulo **no es mantenido por los desarrolladores de Woodpecker** ([página de deployment NixOS](https://woodpecker-ci.org/docs/next/administration/deployment/nixos); URL con `404` al verificar el 2026-12-10, fragmento obtenido por búsqueda; tomar con cautela) | No verificada |
| Drone | **Sin módulo** en [listado `services/continuous-integration`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services/continuous-integration?ref=nixos-26.11) | Paquete activo 2.28.2 — [`pkgs/by-name/dr/drone/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/dr/drone/package.nix) | Licencia en el archivo del paquete (`with lib.licenses`), variante exacta no verificada |
| Lighthouse CI | **Sin módulo** en la lista de módulos de servicios; sí hay paquete `lighthouse` 8.2.3 Apache-2.0 ([`pkgs/by-name/li/lighthouse/package.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/pkgs/by-name/li/lighthouse/package.nix)). Alternativa con módulo: `services.sitespeed-io` ([listado `services/networking`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services/networking?ref=nixos-26.11)) | Paquete CLI, no servicio NixOS | Apache-2.0, 8.2.3 |

Módulos "nuevos" de 26.11 que conviene vigilar por relevancia directa con muelle: `services.zerobyte` (backups sobre restic con UI), `services.garm` (gestor de runners GitHub/Gitea Actions), `services.vouch-proxy` (SSO/OIDC para nginx vía `auth_request`), `services.kener` (status page), `services.tlsrouter` ([release notes 26.11](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)).

### Inferences

- El ecosistema ya proporciona casi todos los *servicios de soporte* que muelle podría necesitar (gate HTTP, backups, notificaciones, monitorización, forges). La decisión rara vez es "hay que implementarlo", sino "¿quién es el dueño de la configuración y del estado?".
- Los "flakes propios" encontrados para estas herramientas son sobre todo configuraciones de un solo operador o módulos de dotfiles (p. ej. Campground para Uptime Kuma), no alternativas genéricas y mantenidas a la altura de los módulos de nixpkgs. Para muelle, depender de nixpkgs es más barato que añadir un input de flake.
- La existencia de un módulo no equivale a estabilidad: `services.webhook` arrastra un issue de 2024 sin resolver sobre sockets, y `services.plausible` no tiene maintainer declarado.

### Gaps

- No se ha verificado el estado de mantenimiento real (actividad de commits, busiest maintainers) más allá de lo declarado en los archivos y las release notes; un maintainer declarado no garantiza respuesta a incidencias.
- No se han encontrado fuentes fiables sobre licencias de Forgejo, Woodpecker, Drone y restic en esta rama; se marcan como no verificadas en lugar de suponerlas.
- No se ha podido abrir la página oficial de Woodpecker (404), por lo que el comentario sobre mantenimiento procede de un fragmento de búsqueda y debe tomarse con cautela.

## 2. Forma idiomática de integrar una herramienta externa como complemento de un módulo NixOS existente

### Takeaway

La forma idiomática es **no declarar el servicio ajeno dentro de muelle**, sino dejar que el módulo ajeno sea el *provider* (`services.foo.enable` en la configuración del operador) y que muelle sea un *consumer* que escribe opciones suyas bajo `mkIf` y lee registros ajenos (`security.acme.certs`, `services.nginx.virtualHosts`, o su propio `services.muelle.registry`). muelle ya hace exactamente esto con `services.webhook`, ACME y nginx.

### Cited Findings

- Un módulo NixOS se define con `imports` / `options` / `config`; las opciones son la interfaz pública, `config` contiene las definiciones y normalmente se envuelve en `mkIf cfg.enable`; `cfg = config.services.foo` es la convención ([wiki NixOS, "NixOS modules"](https://wiki.nixos.org/wiki/NixOS_modules), página editada el 2026-10-21).
- `mkIf` existe precisamente para evitar recursión al condicionar definiciones sobre opciones que el propio módulo puede definir; `mkDefault` (prioridad 1000) permite sobreescribir, `mkForce` (50) y `mkMerge` combinan definiciones condicionales e incondicionales ([Manual NixOS, "Option Definitions"](https://docs.nixos.org/nixos/ch-development/sec-writing-modules/option-def)).
- RFC 42 recomienda un `settings` estructurado en vez de `extraConfig` string, y — clave para muelle — reservar las opciones de primer nivel para las "valiosas" (populares, obligatorias, sensibles) y usar el tiempo ahorrado en "high-level options that tie different NixOS modules together in non-trivial ways (e.g. enableACME)" ([RFC 0042](https://github.com/NixOS/rfcs/blob/master/rfcs/0042-config-option.md), iniciada el 2019-03-10).
- Ejemplo real de consumidor: `services.ntfy-sh.nginx.enable` añade un `services.nginx.virtualHosts` al módulo de nginx en lugar de implementar un servidor web propio ([`ntfy-sh.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/misc/ntfy-sh.nix)). `services.uptime-kuma` va al revés: su descripción dice explícitamente que asume un proxy inverso configurado fuera ([`uptime-kuma.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/monitoring/uptime-kuma.nix)).
- Ejemplo de "registro como fuente de verdad": `services.nginx.virtualHosts.<name>.useACMEHost` referencia una entrada de `security.acme.certs` gestionada por otro módulo ([hilo NixOS Discourse](https://discourse.nixos.org/t/nixos-nginx-acme-ssl-certificates-for-multiple-domains/19608), [documentación ACME](https://discourse.nixos.org/t/https-with-acme-nginx/39468/2)); muelle hace lo mismo con `useACMEHost` sin declarar certificados ([`docs/src/explanation/host-contract.md`](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local).
- Patrón interno de muelle: cada *kind* escribe en `services.muelle.registryEntries` (opción `internal`) y el core lee `services.muelle.registry` (`internal`, `readOnly`), con aserciones de unicidad de nombre y dominio; core sólo consume el registro para hooks, credenciales, directorios y JSON de configuración ([`nix/modules/core/registry.nix`](/home/skolem/src/muelle/nix/modules/core/registry.nix) y [`docs/src/explanation/architecture.md`](/home/skolem/src/muelle/docs/src/explanation/architecture.md), locales). Es el análogo exacto de "consumer vs. provider" dentro de un mismo módulo.
- muelle ya delega el gate HTTP a `services.webhook` (un módulo de terceros en nixpkgs), con un hook por sitio, regla HMAC y `LoadCredential` ([`docs/src/explanation/architecture.md`](/home/skolem/src/muelle/docs/src/explanation/architecture.md), local).
- Si hace falta reemplazar un módulo ajeno, la vía soportada es `disabledModules` (por ruta, ruta relativa a `modulesPath` o clave única), no parchear opciones ajenas ([wiki NixOS](https://wiki.nixos.org/wiki/NixOS_modules)).
- Tendencia incipiente (2026): "modular services" permite importar definiciones de servicio desde un paquete (`imports = [ pkgs.ghostunnel.services.default ];`), con la idea de que módulos legacy se conviertan en wrappers de éstas; el propio issue advierte que no está listo para conversión masiva y que falta un RFC/diseño ([nixpkgs #428084](https://github.com/NixOS/nixpkgs/issues/428084), abierto el 2025-07-24, con debate hasta mayo de 2026). No conviene apoyar muelle en esta API todavía.

### Inferences

- Regla práctica derivada: el complemento se integra con **opciones que apuntan** (`gateVhost`, `indexVhost`, `useACMEHost`, `accessLogFormat`, `secretFile`, `services.webhook`), no con `imports` que declare un servicio ajeno dentro de muelle. Así el operador sigue siendo el único dueño de la autoridad, que es ya el contrato de muelle ([host contract](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local).
- Para servicios nuevos (notificaciones, checks), el patrón recomendado sería: `(a)` opciones en `services.muelle` que nombren un destino/registro ya configurado, y `(b)` un módulo opcional `services.muelle.integrations.<foo>` envuelto en `mkIf cfg.enable` que escriba las opciones de `services.<foo>`, sin duplicar la lógica del servicio.
- RFC 42 sugiere que, si se añade soporte para una herramienta con mucha configuración, conviene exponer pocas opciones de alto nivel y un `settings` opaco antes que copiar decenas de campos: eso reduce el churn cuando la herramienta cambia de versión.

### Gaps

- No se ha encontrado documentación canónica que formalice el término "provider/consumer"; es patrón derivado de la estructura de módulos y de ejemplos reales, no un nombre oficial en el manual.
- No se ha evaluado si `services.muelle.registry` debería exponerse públicamente (hoy es `internal`) para que otros módulos puedan consumir la lista de sitios; sería un cambio de interfaz pública y por tanto de semver.

## 3. Riesgos concretos de adoptar una herramienta externa frente a mantener código propio

### Takeaway

El riesgo dominante no es el código que se ahorra, sino el **churn de opciones y suposiciones**: nixpkgs añade y quita cientos de opciones por release, y varios cambios de 26.11 afectan directamente a las piezas que muelle ya toca (ACME/lego, nginx, PHP-FPM, Forgejo Runner). Adoptar un servicio ajeno dentro del módulo convertiría ese churn en breaking changes de la interfaz pública de muelle.

### Cited Findings

- Churn medido: NixOS 26.05 añadió **85 módulos y 1547 opciones**, y eliminó **25 módulos y 355 opciones** en un solo ciclo ([blog NixOS, 2026-05-30](https://nixos.org/blog/announcements/2026/nixos-2605)).
- Cambios de 26.11 que afectan directamente al stack de muelle ([release notes 26.11](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md), release 2026-12-03):
  - `security.acme` pasa a lego 5.x; cambian los flags, `lego renew` se sustituye por el modo `run` de `lego run`, y `dnsPropagationCheck` se divide en dos opciones; el estado de la cuenta se migra automáticamente. muelle sólo nombra certificados (`useACMEHost`), pero su documentación de certificados depende de este contrato.
  - `services.nginx` cambia `worker_processes` a `auto` (avisa de quitar la directiva de configs propias); muelle inyecta vhosts y `appendHttpConfig`.
  - `pkgs.php` pasa a 8.5 y los pools php-fpm se hardening-ean (capabilities recortadas, `UMask=0007`, `@system-service`, `ProtectHome`); muelle usa pools php-fpm para WordPress y su helper no debe estar bajo `/home` ([host contract](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local).
  - `services.gitea-actions-runner` deja de ser compatible con el ejecutable de Forgejo y hay que migrar a `services.forgejo-runner`.
  - Se eliminan módulos por paquetes abandonados (`services.pghero`, `services.podgrab`, `services.dspam`, `services.haste-server`, `services.sickbeard`, `services.minio`), y otros se reescriben (`crowdsec`) o se renombran (`arsenik` → `kanata-config-aekeynox`): prueba de que "módulo mantenido" no es permanente.
- Privilegios: el módulo `borgmatic` necesita `CAP_DAC_READ_SEARCH CAP_NET_RAW CAP_SETUID CAP_SETGID` y `NoNewPrivileges = false` ([`borgmatic.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/backup/borgmatic.nix)); Gatus pide `CAP_NET_RAW` ([`gatus.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/monitoring/gatus.nix)); ntfy `CAP_NET_BIND_SERVICE` ([`ntfy-sh.nix`](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/modules/services/misc/ntfy-sh.nix)). muelle ya aísla su copia de borg con `CAP_DAC_READ_SEARCH` y un usuario dedicado ([host contract](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local): delegar en otro módulo no elimina ese privilegio, sólo cambia quién lo declara.
- Hardening que puede romper integraciones: en 26.11 los pools php-fpm reducen capacidades y avisan de que hooks `preStart` que inicializan cosas probablemente fallarán ([release notes 26.11](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)). muelle usa un *site helper* por socket precisamente porque sus unidades corren como `muelle` con `NoNewPrivileges` y no pueden cambiar de usuario ([arquitectura](/home/skolem/src/muelle/docs/src/explanation/architecture.md), local).
- Acoplamiento a GitHub: ADR 0001 mantiene GitHub como único adaptador de `ArtifactSource` y señala a Forgejo como el segundo; Forgejo Actions copia la semántica de GitHub y ha tenido que introducir breaking changes en v13 por `actions/artifact@v4` al perseguir un protocolo implementado sólo en el servidor de GitHub ([Forgejo monthly report, 2025-09-05](https://forgejo.org/2025-08-monthly-report/)). El runner pasó por un año de correcciones de seguridad y una v10.0.0 con regresión corregida en una hora ([misma fuente](https://forgejo.org/2025-08-monthly-report/)).
- Superficie de ataque: añadir Umami/Plausible implica PostgreSQL/ClickHouse/PHP-FPM y un panel HTTP; Gatus/Uptime Kuma añaden un servicio con acceso a la red; ntfy/Gotify añaden un canal de notificaciones autenticado. Cada uno amplía lo que hay que documentar en el host contract, que por diseño debe enumerar *toda* suposición sobre el host ([host contract](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local).
- Coste de semver: muelle versiona dos interfaces públicas (opciones del módulo NixOS y payload/action); un cambio de opción pública es major ([`docs/src/guides/versioning.md`](/home/skolem/src/muelle/docs/src/guides/versioning.md) y [AGENTS.md](/home/skolem/src/muelle/AGENTS.md), locales). Importar opciones de un módulo ajeno dentro de las opciones de muelle acoplaría su semver al de nixpkgs, que no ofrece garantías de estabilidad por release.

### Inferences

- Mantener código propio tiene coste, pero el código propio de muelle es Python stdlib sin dependencias runtime y con un conjunto pequeño de archivos con límites claros (`download.py`, `store.py`, `dump.py`, `client.py`), por lo que su superficie de churn es mucho menor que la de un servicio externo con base de datos y UI ([arquitectura](/home/skolem/src/muelle/docs/src/explanation/architecture.md) y [ADR 0001](/home/skolem/src/muelle/docs/src/explanation/decisions/0001-decoupling.md), locales).
- El criterio de riesgo debería ser: ¿la herramienta ajena posee la máquina de estados (autoridad sobre sitios, rutas, slots)? Si es así, adoptarla contradice el diseño de muelle; si sólo presta un transporte o un canal, puede estar detrás de una opción.
- El hash-pinning semanal de `flake.lock` y los pins por SHA de GitHub Actions mitigan el riesgo de supply chain, pero **no** mitigan el riesgo de breaking changes en opciones: ésos aparecen al actualizar nixpkgs y sólo se detectan con `nix flake check` + tests de evaluación/paridad/VM.

### Gaps

- No se han cuantificado los costes de mantenimiento (horas, frecuencia de PRs) de los módulos de nixpkgs comparados con el código propio de muelle; no hay fuente pública para esa comparación.
- No hay datos sobre frecuencia real de incidentes de seguridad en cada herramienta; sólo se cite el caso documentado del runner de Forgejo.

## 4. ¿Existe un "site manager" integral en el ecosistema NixOS?

### Takeaway

**No se ha encontrado** un módulo NixOS (ni flake mantenido) que haga deploy + previews + backups + UI + checks con una sola autoridad declarativa como muelle. Lo que existe son piezas que se componen: módulos de servicio de un propósito, herramientas de deploy de sistema completo y paneles PaaS basados en Docker que quedan fuera del modelo de módulos NixOS.

### Cited Findings

- La arquitectura de NixOS es explícitamente composable: "NixOS produce una configuración completa combinando componentes más pequeños, aislados y reutilizables: módulos", y el wiki enumera el patrón `services.<foo>.enable` + dependencias entre módulos ([wiki NixOS, "NixOS modules"](https://wiki.nixos.org/wiki/NixOS_modules)).
- El volumen de módulos de un solo propósito es enorme: el listado de `nixos-26.11` incluye decenas de categorías y cientos de módulos individuales ([API GitHub, `nixos/modules/services`](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services?ref=nixos-26.11)); 26.05 añadió 85 módulos nuevos en un ciclo ([blog NixOS](https://nixos.org/blog/announcements/2026/nixos-2605)).
- Las alternativas de deploy encontradas son de sistema, no de sitio: `services.self-deploy` hace `git fetch` de un repo y evalúa un atributo del flake para autoredesplegar la configuración NixOS ([módulo](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/system/self-deploy.nix), [hilo Discourse](https://discourse.nixos.org/t/how-to-use-services-self-deploy/20696)); `deploy-rs` despliega perfiles Nix ([artículo de ejemplo](https://ankarhem.dev/posts/deploying-this-blog)); `clonix` gestiona deployments declarativos por rsync ([repo](https://github.com/tulilirockz/clonix)). Ninguno cubre previews por rama, rotación de slots, listing ni backups de sitios.
- Paneles tipo Coolify/Dokploy/CapRover se presentan como PaaS autocargado para contenedores Docker con Dashboard, HTTPS automático y previews de PR ([comparativa](https://qovery.com/blog/coolify-alternatives-compared), [comparativa 2026](https://encore.dev/articles/coolify-alternatives)); son sustitutos del stack, no complementos importables como módulo NixOS.
- El propio "Modular Services" de 2026 apunta a que el ecosistema quiere **más composición**, no menos: definiciones de servicio importables desde paquetes y capas de compatibilidad con módulos legacy ([issue #428084](https://github.com/NixOS/nixpkgs/issues/428084)).

### Inferences

- muelle ocupa un hueco real: un "site manager" declarativo centrado en el sitio (no en la máquina) con previews, backup y gate. Su ventaja no es tener más funcionalidad que las piezas sueltas, sino que la **autoridad** está en un único módulo y el CI no puede alterar la configuración ([arquitectura](/home/skolem/src/muelle/docs/src/explanation/architecture.md), local).
- Adoptar un panel tipo Coolify equivaldría a cambiar de modelo (Docker/imperativo) y a perder la garantía de "pull, not push"; no es una integración, es una sustitución del proyecto.

### Gaps

- No se puede demostrar la ausencia total de forma exhaustiva: la búsqueda cubrió nixpkgs, módulos de deploy conocidos y paneles PaaS, pero puede existir un proyecto de nicho no indexado. Conviene formular la conclusión como "no encontrado en las fuentes consultadas".
- No se ha buscado en NUR (Nix User Repository) de forma sistemática; los flakes de terceros encontrados son configuraciones personales, no soluciones integrales.

## 5. Tendencias 2025-2026 y qué significan para Python stdlib

### Takeaway

El ecosistema se mueve en dos direcciones compatibles con muelle: **Forgejo Actions como CI autocargado** (con runner ya en nixpkgs 26.11) y **servicios pequeños y composables** (nuevos módulos de un propósito); los paneles tipo Coolify crecen fuera de NixOS. Ninguna tendencia hace obsolete el núcleo Python stdlib de muelle; al contrario, refuerza el valor de un adaptador delgado y replacement-barato.

### Cited Findings

- Forgejo: 26.11 introduce `services.forgejo-runner` y rompe la compatibilidad de `services.gitea-actions-runner` ([release notes 26.11](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)); en 2025 Forgejo fusionó el código de `act` en el runner (28 de julio de 2025), añadió validación de esquemas de workflows y reusable workflows, y reportó un año de trabajo en seguridad del runner ([Forgejo monthly report, 2025-09-05](https://forgejo.org/2025-08-monthly-report/)). Hay discusión activa sobre runners NixOS y caché Nix en Forgejo Actions en 2026 ([Discourse #77191](https://discourse.nixos.org/t/nix-cache-and-nixos-ci-runners-in-forgejo-actions/77191), [artículo](https://simonshine.dk/articles/forgejo-actions-nixos-runners)).
- Servicios pequeños: la lista de nuevos módulos de 26.11 está llena de utilidades de una sola función — `dufs`, `yopass`, `tlsrouter`, `gocron`, `kener`, `gophernicus`, `udp514-journal`, `dux-calendar` — ([release notes 26.11](https://github.com/NixOS/nixpkgs/blob/nixos-26.11/nixos/doc/manual/release-notes/rl-2611.section.md)).
- "Modular services" es explícitamente experimental y controvertido en 2026: se propone importar `pkgs.<pkg>.services.default`, pero los mantenedores piden primero un RFC/diseño y advierten de interfaces "fail-open" que pueden generar configuraciones inseguras en sistemas no-systemd ([issue #428084](https://github.com/NixOS/nixpkgs/issues/428084), comentarios de febrero-mayo de 2026).
- Paneles: Coolify y similares se comparan como alternativas PaaS para Docker, con previews de PR y panel web, pero no aparecen como módulos en el árbol de nixpkgs consultado ([comparativa](https://encore.dev/articles/coolify-alternatives), [listado de módulos 26.11](https://api.github.com/repos/NixOS/nixpkgs/contents/nixos/modules/services?ref=nixos-26.11)).
- Dentro de muelle, ADR 0001 decide mantener GitHub acoplado pero aislado tras `ArtifactSource`, con Forgejo como segundo adaptador "cuando haya un usuario real", y mantiene notificaciones y métricas como "not started" ([ADR 0001, 2026-12](/home/skolem/src/muelle/docs/src/explanation/decisions/0001-decoupling.md), local). El cliente Python importa sólo `muelle.protocol` y stdlib para poder ejecutarse directamente desde el checkout en la acción ([arquitectura](/home/skolem/src/muelle/docs/src/explanation/architecture.md), local).

### Inferences

- Para muelle, la tendencia a Forgejo Actions **no** exige migrar hoy: valida que la apuesta por un adaptador delgado es correcta y que el día que aparezca un segundo usuario real habrá un módulo NixOS (`services.forgejo-runner`) y un protocolo compatible esperando.
- Python stdlib sigue siendo una ventaja: evita depender del ciclo de versiones de librerías de terceros en el mismo momento en que nixpkgs elimina y renombra módulos a ritmo de decenas por release.
- La aparición de `services.zerobyte` (backups con UI sobre restic) y `services.vouch-proxy` (SSO para nginx) sugiere dónde podrían aparecer "segundos usuarios" antes que en CI: notificaciones y gate. Pero ambas son todavía módulos nuevos en 26.11, sin historial largo.

### Gaps

- No hay datos de adopción que permitan afirmar que Forgejo Actions "gana" frente a GitHub Actions o a los paneles PaaS; sólo hay evidencia de actividad y de disponibilidad de módulo.
- No se ha consultado la Nix Community Survey 2026, que podría matizar la percepción de tendencias.

## 6. Veredicto final desde arquitectura

### Takeaway

**Integrar como complementos opcionales y gobernados por opciones:** webhook (ya integrado), notificaciones (ntfy/Gotify), checks (Gatus/Uptime Kuma) y, si aparece un segundo usuario real, Forgejo Runner. **Mantener propio:** el núcleo Python (receiver/worker/client/index/backup), el registry, los kinds y la semántica de slots/previews/gate. Criterio: un adaptador hasta que haya un segundo usuario real, y preferir siempre "opción que apunta a un servicio" antes que "módulo que declara el servicio".

### Cited Findings

- El criterio explícito del proyecto es "ports and adapters, with one adapter until a second one is needed"; la tabla de ADR 0001 marca GitHub y borg como acoplados pero aislados, Forgejo como segundo adaptador potencial, y nginx/systemd/NixOS como acoplamiento base aceptado ([ADR 0001, 2026-12](/home/skolem/src/muelle/docs/src/explanation/decisions/0001-decoupling.md), local).
- La autoridad del módulo (sites, entornos, vhosts, unidades, gate) está recogida en el architecture y en el host contract; cualquier herramienta nueva añadiría una suposición que hay que documentar en ese contrato para no romper la regla "todo supuesto del host está escrito" ([host contract](/home/skolem/src/muelle/docs/src/explanation/host-contract.md), local).
- Los dos interfaces públicos (opciones NixOS y payload/action) son semver; un cambio de opción pública es major ([guía de versioning](/home/skolem/src/muelle/docs/src/guides/versioning.md), local).
- Los módulos externos ya cubren las piezas candidatas y conviene consumirlos como providers (`services.webhook`, `services.ntfy-sh`, `services.gatus`, `services.uptime-kuma`, `services.gotify-server`, `services.forgejo-runner`), no reimplementarlos ([tabla de la sección 1](#1-qué-herramientas-ya-tienen-módulo-nixos-mantenido-nixpkgs-o-flake)).
- El patrón idiomático (`mkIf`, `mkDefault`, `settings` estructurado, opciones de alto nivel que atan módulos, registros de sólo lectura) está documentado en [Manual NixOS](https://docs.nixos.org/nixos/ch-development/sec-writing-modules/option-def), [RFC 42](https://github.com/NixOS/rfcs/blob/master/rfcs/0042-config-option.md) y [wiki NixOS](https://wiki.nixos.org/wiki/NixOS_modules).

### Inferences

Criterio de decisión propuesto, en forma de cuatro preguntas que una herramienta debe pasar antes de entrar en muelle:

1. **¿Quién es la autoridad?** Si la herramienta quiere decidir qué sitios, rutas o unidades existen, se rechaza o se deja como provider externo. muelle decide; la herramienta presta un canal.
2. **¿Hay un segundo usuario real?** Si no, se mantiene el adaptador actual. Éste es el criterio que ya usa ADR 0001 para GitHub/borg y que descarta migrar a Forgejo Actions hoy ([ADR 0001](/home/skolem/src/muelle/docs/src/explanation/decisions/0001-decoupling.md), local).
3. **¿Añade suposiciones al host contract?** Si son nuevas (nuevo socket, nueva BD, nuevo privilegio `CAP_DAC_READ_SEARCH`, nuevo proveedor de identidad), el coste de documentación y tests (pytest, ruff, ty, nixfmt, `nix flake check` con eval, paridad y VM test) debe pagarse explícitamente en el PR.
4. **¿Acopla el semver de muelle al de la herramienta?** Si sus opciones se filtran en `services.muelle.*`, cualquier cambio ajeno puede ser un major de muelle. Preferir un módulo de integración opcional con `mkIf` y opciones que nombren un registro ajeno.

Aplicación concreta:

- **Integrar ya / mantener integrado:** `services.webhook` como gate (hecho), `security.acme.certs` vía `useACMEHost` (hecho), nginx como constructor de vhosts (hecho).
- **Integrar como opciones opcionales, sin declarar el servicio:** destinos de notificación (ntfy-sh, Gotify) y checkers (Gatus, Uptime Kuma) — ADR 0001 ya reserva "Notifications" y "Metrics" como superficies no iniciadas; conviene que el operador active `services.<foo>.enable` y muelle sólo nombre el canal.
- **No integrar en el core:** Umami/Plausible (añaden PHP/Postgres/ClickHouse y una UI), Coolify/Dokploy (cambian el modelo a contenedores), Drone/Lighthouse CI (sin módulo NixOS en 26.11).
- **Vigilar, no adoptar aún:** `services.forgejo-runner` (segundo adaptador de CI cuando haya usuario real), `services.zerobyte` (posible segundo adaptador de backup), `modular services` de nixpkgs (API experimental en 2026).
- **Mantener propio:** Python stdlib del worker/receiver/client/index/backup, el registry de sitios y la lógica de slots/previews; son el diferenciador y su coste de churn es bajo frente al de un servicio externo.

### Gaps

- El veredicto asume que la maintainer de muelle valora más la estabilidad de interfaz que la reducción de líneas de código; si el objetivo fuera reducir código propio a cualquier precio, el balance podría cambiar.
- No se ha validado empíricamente (con un prototipo de módulo de integración) que `mkIf` + opciones de registro eviten conflictos de prioridad con los módulos de terceros; la recomendación se basa en la semántica documentada del module system.
