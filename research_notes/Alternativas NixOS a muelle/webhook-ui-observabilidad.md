# Alternativas NixOS a muelle: capa de entrada (webhook), estado de trabajos, interfaz web y observabilidad

> Notas de investigación, estado a **diciembre de 2026**. Sin datos de operador concretos.
> Clasificación usada: **reemplaza** (sustituye una pieza de muelle), **complementa** (se integra consumiendo los JSON/acciones de muelle), **no aplica** (resuelve otro problema o introduce una autoridad ajena al módulo NixOS).
> Fuentes primarias preferidas; cuando la fuente es una comparativa o un blog se indica explícitamente.

---

## Q1. ¿Qué alternativas maduras a `adnanh/webhook` existen para recibir webhooks HMAC en NixOS, y qué ofrece cada una?

### Takeaway

`adnanh/webhook` ya cubre casi todo lo que muelle necesita en la capa de entrada (HMAC-SHA256, reglas, ejecución de un comando por hook, `services.webhook` en nixpkgs); las alternativas maduras o bien resuelven un problema distinto (relay para NAT, gateway SaaS con cola y reintentos), o bien son el propio emisor del webhook (Gitea/Forgejo/GitHub) y no un receptor sustituto. **Veredicto parcial: no reemplazar; como mucho complementar con un relay sólo si el problema es de ingress, no de verificación HMAC.**

### Cited Findings

- `adnanh/webhook` es un servidor Go ligero: recibe la petición, parsea headers/payload/query, comprueba reglas y ejecuta un comando;para hooks JSON/YAML, con `payload-hmac-sha1|sha256|sha512`, IP whitelist, reglas `and/or/not`, `hotreload`, prefijo de URL `-urlprefix` (por defecto `hooks`) y escucha por defecto en `0.0.0.0:9000`. — [README](https://github.com/adnanh/webhook); [Hook-Rules.md](https://github.com/adnanh/webhook/blob/master/docs/Hook-Rules.md); [Webhook-Parameters / DeepWiki deployment](https://deepwiki.com/adnanh/webhook/6-deployment); [Security / DeepWiki](https://deepwiki.com/adnanh/webhook/5-security)
- `m match` con `type: payload-hmac-sha256` valida el HMAC del cuerpo contra un header; admite varios hashes separados por comas y formatos con prefijo `sha256=`. Esto es exactamente la regla que usa muelle. — [Hook-Rules.md](https://github.com/adnanh/webhook/blob/master/docs/Hook-Rules.md); [Signature verification / DeepWiki](https://deepwiki.com/adnanh/webhook/5.1-signature-verification)
- `webhookd` (ncarlier/webhookd) es un servidor Go minimalista: los hooks son **scripts ejecutables en un directorio** (`./scripts`), el path define la URL (`http://host:8080/<path>`), inyecta query params/headers/body como variables de shell y añade `hook_id`, `hook_name`, `hook_method`, `x_forwarded_for`, `x_webauth_user`. Soporta respuesta streaming o bloqueante. **No encontré documentación de un módulo NixOS `services.webhookd`** (sólo el proyecto y sus opciones CLI/env). — [ncarlier/webhookd](https://github.com/ncarlier/webhookd); [etc/default/webhookd.env](https://github.com/ncarlier/webhookd/blob/master/etc/default/webhookd.env)
- `gosmee` (chmouel/gosmee) es un **relay/replayer** de webhooks: servidor público o cliente que reenvía a un servicio interno, con soporte para `smee.io`, canal propio con clave de cifrado, modo `--saveDir` para guardar y replay, y despliegue Kubernetes. Está **en nixpkgs** (`nix run nixpkgs#gosmee`) y trae ejemplos de unidades de sistema. Resuelve el problema de "detrás de NAT/VPN", **no** el de verificación HMAC ni el de spool/trabajos. — [chmouel/gosmee](https://github.com/chmouel/gosmee); [misc/](https://github.com/chmouel/gosmee/tree/main/misc)
- Existe un módulo NixOS de terceros `patflynn/github-relay` que recibe webhooks de GitHub vía **Tailscale Funnel** y los despacha a múltiples consumidores locales: un endpoint, varios subscribers, HTTPS automático sin DNS ni port forwarding. Es un ejemplo de "ingress como módulo", no de receptor HMAC general. — [patflynn/github-relay](https://github.com/patflynn/github-relay)
- Hookdeck separa dos productos: **Event Gateway** (recepción/routing, **cerrado y sólo cloud**; 10.000 eventos/mes gratis, desde $39/mes) y **Outpost** (envío, Apache 2.0, autoalojable, colas RabbitMQ/Kafka/SQS/etc.). La documentación oficial de Hookdeck dice explícitamente que "Hookdeck Event Gateway, ... is not open source" y que para ejecutar un script al llegar un webhook se usan adnanh/webhook o webhookd. — [Hookdeck: best open-source webhook tools](https://hookdeck.com/webhooks/platforms/best-open-source-webhook-tools); [Hookdeck pricing](https://hookdeck.com/pricing); [Outpost pricing](https://hookdeck.com/outpost/pricing)
- Alternativas de gateway autoalojadas: **Convoy** (Elastic License 2.0, Community gratis, Premium $999/mes; incoming+outgoing), **Hook0** (SSPL, autoalojamiento completo, pero **no recibe** webhooks, sólo envía), **Svix** (MIT, sobre todo envío; ingest de recepción en planes de pago). Ninguna aparece como módulo NixOS en las fuentes consultadas. — [Hook0: Hookdeck alternatives](https://www.hook0.com/hookdeck-alternatives); [Webhook Admin: comparative](https://webhookadmin.com/en/blog/webhook-delivery-services-compared); [Hookdeck: best webhook infrastructure platforms](https://hookdeck.com/webhooks/platforms/best-webhook-infrastructure-platforms)
- **Gitea** puede ser el emisor: webhooks a nivel repo/organización/usuario/sistema, con `Secret` que firma el cuerpo crudo con HMAC, `X-Gitea-Event`, `X-Gitea-Delivery`, branch filter, "Recent Deliveries" y botón de reenvío; formatos Gitea/Gogs/Slack/Discord/Telegram/etc. — [Gitea webhooks](https://docs.gitea.com/usage/repository/webhooks)
- **Forgejo** emite `X-Forgejo-Signature` (HMAC-SHA256 en hex), más headers de compatibilidad `X-Gitea-*`, `X-Gogs-*` y `X-Hub-Signature-256` con el mismo digest; guarda historial de entregas con request/response y reenvío, y tiene un tipo de webhook "SourceHut Builds" que envía manifiestos. Es decir, un receptor preparado para GitHub funciona contra Forgejo sin cambios. — [Forgejo webhooks](https://forgejo.org/docs/latest/user/repository/webhooks); [How to receive webhooks from Forgejo](https://spiderhash.io/blog/how-to-receive-webhooks-from-forgejo)
- Un hilo de NixOS Discourse de 2022 ya planteaba el mismo dilema: módulo de webhook vs. usar una clave SSH de Github que sólo pueda ejecutar un script de deploy, con la ventaja de que el log del deploy aparece en la UI de GitHub Actions. — [NixOS Discourse: GitHub hook for auto-deploys?](https://discourse.nixos.org/t/github-hook-for-auto-deploys/7617)

### Inferences

- **No aplica (no reemplazar)**: cambiar `services.webhook` por webhookd no aporta nada a muelle: se pierde el motor de reglas HMAC y se gana un modelo de "script por hook" que muelle ya tiene resuelto en `muelle-receive` (validación contra tabla Nix, spool, worker, respuesta `{id,url}`). Además muelle ya depende de un único binario con módulo NixOS propio; añadir otro receptor duplicaría la superficie de ataque y la configuración.
- **Complementa (sólo si hay problema de ingress)**: `gosmee` o un módulo tipo `github-relay` permiten recibir webhooks cuando el host está detrás de NAT sin exponer el vhost; pero el host contrato de muelle **exige** que `domain` sea alcanzable desde CI por HTTPS y que `/hooks/` y `/status/` no estén tras el gate, así que el relay no es necesario en el contrato actual. — [host-contract.md](/home/skolem/src/muelle/docs/src/explanation/host-contract.md)
- **No aplica (cambia el modelo)**: Hookdeck/Svix/Convoy/Hook0 son gateways con cola, reintentos y UI de entregas; son atractivos si muelle dejara de ser pull-based y necesitaraObservable sobre cada entrega, pero introducen una autoridad externa (o un servicio con base de propia) y, en el caso de Hookdeck, un SaaS. La validación HMAC ya ocurre en el host; un gateway sólo desplazaría el problema.
- **Complementa (emisor)**: Gitea/Forgejo son el *origen* del POST, no un receptor alternativo. Su compatibilidad con `X-Hub-Signature-256` significa que un mismo hook de muelle sirve para GitHub y Forgejo sin forks, siempre que el payload tenga los campos que valida `muelle-receive`.

### Gaps

- No confirmé si nixpkgs expone hoy un paquete `webhookd` mantenido ni un módulo `services.webhookd`; las fuentes consultadas sólo documentan el proyecto aguas arriba.
- No investigué en detalle **GitHub Apps** como emisor (instalaciones, tokens, permisos por repo) frente a webhooks de repositorio; tampoco n8n/Node-RED como receptores (no aparecieron fuentes fiables en esta ronda).
- No verifiqué el estado de mantenimiento de `patflynn/github-relay` (es un repositorio de terceros, no nixpkgs).

---

## Q2. ¿Existe un panel/dashboard autoalojado que ya muestre "sitios + entornos + trabajos + logs + backup freshness + alertas" y pueda consumir los JSON de muelle en lugar de construir la UI propia?

### Takeaway

**No existe un panel que traiga esa combinación lista para consumir los JSON de muelle.** Los que más se acercan son **Homepage/Dashy** (consumen cualquier JSON por configuración YAML) y **Grafana + Infinity** (consume JSON por URL con transformaciones y alertas), pero ambos son *visualizadores genéricos*: requieren mapear los esquemas de muelle a widgets y no ofrecen las páginas de detalle por sitio, el log tabular con líneas enlazables ni los flujos destructivos con doble confirmación del mockup de la branch `feat/55-web-ui-design`. **Complementa**, no reemplaza.

### Cited Findings

- **Homepage** es un dashboard estático y rápido, con >100 integraciones, configurado en YAML, con todos los requests a backends proxyados para ocultar claves. **No incluye ninguna capa de autenticación**: los autores recomiendan explícitamente ponerlo detrás de un reverse proxy con autenticación/SSL o VPN. — [gethomepage/homepage README](https://github.com/benphelps/homepage)
- El widget `customapi` de Homepage consulta **cualquier API JSON** y mapea rutas con notación punto (`field`), con formatos `bytes`, `bitrate`, `percent`, `duration`, `date`, `size`, modos `block`, `list` y `dynamic list` (itera un array). Ejemplo real de uso para backup freshness: mapear `last_cron` con `format: relativeDate` y `next_cron`. — [Creating Custom Widgets / DeepWiki](https://deepwiki.com/gethomepage/homepage/8.2-creating-custom-widgets); [Nautical Backup + Homepage](https://minituff.github.io/nautical-backup/advanced/homepage-dashboard)
- **Dashy** ofrece un widget de "API Response" **broadly compatible** con el `customapi` de Homepage: `url`, `refreshInterval`, `username/password`, `headers`, `requestBody`, `mappings` y `useProxy`. — [Dashy widgets](https://dashy.to/docs/widgets)
- **Grafana + Infinity datasource**: plugin oficial que consulta **JSON, CSV, XML, GraphQL y HTML** desde URLs, con root selector (JSONata/JQ/UQL), columnas, transformaciones, alertas y paneles; la configuración puede provisionarse como YAML (`type: yesoreyeram-infinity-datasource`, `allowedHosts`, headers secretos). — [Infinity JSON docs](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/data-formats/json/); [SKILL.md de configuración](https://github.com/grafana/grafana-infinity-datasource/blob/main/skills/configuring-yesoreyeram-infinity-datasource/SKILL.md); [README del plugin](https://github.com/grafana/grafana-infinity-datasource)
- **Gatus** es un dashboard de salud orientado a desarrolladores: checks HTTP/TCP/ICMP/DNS/WebSocket/gRPC con **condiciones** (`[STATUS] == 200`, `[BODY].status == UP`), configuración YAML versionable, historial y estado; módulo NixOS `services.gatus` con `settings` (YAML generado), `configFile`, `environmentFile` y `openFirewall`. — [Gatus](https://github.com/TwiN/gatus); [NixOS gatus.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/monitoring/gatus.nix); [linuxlinks overview](https://www.linuxlinks.com/gatus-developer-oriented-status-dashboard)
- **Uptime Kuma** es la alternativa UI-first: >20 tipos de monitor, status pages personalizables, 90+ canales de notificación, 2FA, SQLite/MariaDB. La comparativa 2026 resume la disyuntiva: "elige Uptime Kuma si quieres monitorizar haciendo clic y una status page pública; elige Gatus si tu infraestructura vive en git". Es Node.js + base de datos, con configuración en SQLite (sin diff ni review) y techo práctico ~100–150 monitores. — [Uptime Kuma vs Gatus (bitdoze, 2026)](https://www.bitdoze.com/uptime-kuma-vs-gatus/); [Self-Hosted Uptime Monitoring 2026 (valebyte)](https://valebyte.com/en/blog/self-hosted-uptime-monitoring-2026-uptime-kuma-and-what-to-run-around-it/); [Uptime Kuma](https://github.com/louislam/uptime-kuma)
- **Healthchecks** es un "dead man's switch" para cron: espera pings por periodo/cron/OnCalendar, distingue "job nunca corrió" de "job colgado", acepta éxito/inicio/fallo/log y tiene 25+ integraciones. Módulo NixOS `services.healthchecks` (gunicorn + `sendalerts`, `DB` sqlite/postgres/mysql, `SECRET_KEY_FILE`, `settingsFile`). — [Self-hosted cron monitoring 2026](https://cronradar.com/blog/self-hosted-cron-monitoring); [NixOS healthchecks.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/web-apps/healthchecks.nix)
- Existe un dashboard Grafana público para Uptime Kuma con barra de resumen, tabla de monitores, timeline UP/DOWN, certificados y uptime ratio: muestra que **Grafana sí puede representar el tipo de "barra de resumen" del mockup**, pero a costa de construir el dashboard. — [Grafana dashboard 25062](https://grafana.com/grafana/dashboards/25062-uptime-monitor/)
- **sourcehut** es la referencia estilística del mockup: builds.sr.ht expone GraphQL (junto a git/pages/meta), con playgrounds y tokens OAuth/PAT; pages.sr.ht sirve sitios estáticos con `hut pages publish`. Es software libre autoalojable (`man.sr.ht/installation.md`), pero su instalación es un conjunto de servicios con base de datos, **no un módulo NixOS**. — [GraphQL on SourceHut](https://man.sr.ht/graphql.md); [docs.sourcehut.org](https://docs.sourcehut.org/); [self-hosting](https://man.sr.ht/installation.md); [hut pages publish](https://srht.site/quickstart)

### Inferences

- **No aplica como reemplazo**: ninguna herramienta consultada entiende los conceptos de muelle (slot next/preview, `appName`, dominio wildcard, spool, backup freshness por sitio, doble confirmación, audit log). Incluso Homepage, que puede mostrar "sitios + trabajos" vía `customapi`, sólo pinta valores escalares o listas: no tiene navegación a detalle por sitio ni acciones encoladas.
- **Complementa (recomendado como capa de resumen)**: publicar un `index.json` ya previsto (`muelle-index`) y consumirlo desde Homepage (`customapi` con `dynamic list`) o Grafana (Infinity) da la barra de resumen del mockup con **cero código nuevo en muelle** y sin romper la autoridad de Nix. Esto encaja con la UI read-mostly: la configuración sigue en Nix, el panel sólo lee.
- **Complementa (salud, no estado de deploy)**: Gatus/Uptime Kuma/Healthchecks cubren "¿está el sitio arriba?", "¿el backup corrió?" y "¿el cron falló?", pero **no** "¿en qué paso está el trabajo #123?". Son complementos naturales de #61/#65, no sustitutos del `/status/<id>` de muelle.
- **No aplica (inyección de estado)**: Coolify/Dokku/CapRover/Portainer/Watchtower están orientados a contenedores y son **plataformas de despliegue** por derecho propio; Coolify, por ejemplo, recibe el webhook de Gitea/Forgejo en su propia URL con su propio secreto y dispara su propio deploy. Adoptarlos sería reemplazar muelle, no observarlo. — [Coolify + Gitea](https://coolify.io/docs/applications/sources/gitea)
- La restricción de Homepage ("sin autenticación propia, detrás de proxy") es **armonizable** con el contrato de muelle: el gate del proxy protege `location /` y deja `/hooks/` y `/status/` públicos para CI; el panel puede vivir en el vhost protegido leyendo el índice estático. — [host-contract.md](/home/skolem/src/muelle/docs/src/explanation/host-contract.md)

### Gaps

- No verifiqué módulo NixOS ni estado de mantenimiento de Homepage, Dashy, Heimdall, Coolify, Dokku, CapRover, Portainer ni Watchtower; Heimdall en particular no apareció en ninguna fuente de esta ronda.
- No hay evidencia de que ningún panel pueda *ejecutar* acciones de muelle (encolar un trabajo, confirmar un flujo destructivo) respetando la autoridad del módulo NixOS; el mockup asume que sí.
- No contrasté el esquema real de `index.json` de la branch con los `mappings` de Homepage, así que no puedo afirmar que el mapeo sea directo sin adaptación.

---

## Q3. ¿Qué herramientas resuelven mejor el log de trabajos y su visualización (Loki/Grafana, journals web, sr.ht logs) y el estado de deployments (GitHub/Forgejo deployment statuses)?

### Takeaway

Para logs, la opción madura y con módulo NixOS es **journald → Loki (Alloy/Promtail) → Grafana**, pero es un stack de observabilidad completo, no un visor de logs de trabajo con líneas enlazables. Para estado de deployments, la primitiva equivalente en forges es el **commit status** (`/statuses/{sha}`), que GitHub popularizó y Forgejo/Gitea replican; **complementa** al `{id,url}` de muelle pero no lo reemplaza.

### Cited Findings

- Loki es el "Prometheus de los logs": indexa por etiquetas, almacena líneas comprimidas, se consulta con LogQL y se empareja con Grafana; el agente puede ser Promtail, Vector o Fluent Bit. — [Grafana/Prometheus/InfluxDB/Loki explained](https://www.bigiron.cc/guides/grafana-prometheus-influxdb-loki-the-observability-stack)
- NixOS tiene **módulo `services.loki`** con `configuration` (JSON validado con `loki -verify-config`), `configFile`, `extraFlags`, usuario/grupo dedicados y hardening. — [NixOS loki.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/monitoring/loki.nix)
- Grafana Alloy puede leer el journal directamente con `loki.source.journal`, con `matches` (sintaxis de journalctl), `labels`, `format_as_json` y etiquetas especiales `__journal_priority`/`__journal_priority_keyword`; requiere que el usuario `alloy` pertenezca a `adm` y `systemd-journal`. — [Alloy: loki.source.journal](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.journal)
- Alternativa sin stack: **`services.journald.gateway`** expone el journal por HTTP (opciones `enable`, `port` 19531, `system`, `user`, `merge`, `cert`/`key`/`trust`, `gateway.user`). Es un API de journald, no una UI de logs de trabajo. — [Aux Docs: NixOS Journald](https://aux-docs.pyrox.pages.gay/NixOS/services/journald); [journald-gateway.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/system/boot/systemd/journald-gateway.nix)
- La documentación de muelle ya define que el daemon del webhook escucha en `127.0.0.1:<port>`, que systemd gestiona `webhook.service`, `muelle-prune.timer`, `muelle-inventory.timer`, `muelle-backup.timer`, `muelle-backups-inventory.timer` y los sockets `muelle-site-<name>.socket`, y que `/status/<id>` debe quedar accesible desde CI. — [host-contract.md](/home/skolem/src/muelle/docs/src/explanation/host-contract.md)
- GitHub ofrece APIs REST separadas para **deployments**, **environments** y **deployment statuses**, además de commit statuses/check runs; son el mecanismo con el que una plataforma escribe el resultado del deploy en el commit. — [REST API endpoints for deployments](https://docs.github.com/en/rest/deployments)
- Forgejo/Gitea exponen la misma primitiva: `POST /api/v1/repos/{owner}/{repo}/statuses/{sha}` con `state`, `target_url` y `description`. Un artículo de 2026 sobre integraciones Forgejo+Woodpecker señala que la parte que normalmente falta es precisamente el **status write-back**: sin él el deploy ocurre pero no es visible en el commit, y con Woodpecker se ven dos checks separados. — [Forgejo + Woodpecker: reporting status back](https://bex.co/blog/2026/07/31/forgejo-woodpecker-ci-self-hosted-pipeline)
- Forgejo mantiene un registro de "Recent Deliveries" con request/response y reenvío; es el análogo, en el emisor, a lo que el mockup pide como log tabular. — [Forgejo webhooks](https://forgejo.org/docs/latest/user/repository/webhooks)
- SourceHut expone builds.sr.ht vía GraphQL (con playground) y sus build logs son la referencia visual del mockup tipo sourcehut. — [GraphQL on SourceHut](https://man.sr.ht/graphql.md)

### Inferences

- **Complementa (logs)**: Loki/Grafana es la mejor opción *genérica* y ya integrada en NixOS, pero no sustituye al log tabular del mockup: no entiende "paso", "clave en negrita" ni "número de línea enlazable" sin que muelle emita esos campos como etiquetas y sin que alguien construya el panel. Si muelle ya escribe el log estructurado en su spool, exponerlo como JSON es más barato que duplicarlo en Loki.
- **Complementa (estado)**: escribir un deployment/commit status en GitHub o Forgejo al terminar un trabajo da visibilidad dentro del forge, con la URL `{id,url}` como `target_url`. Es una extensión natural del payload actual y no cambia quién decide el estado (sigue siendo muelle/Nix).
- **No aplica (como reemplazo)**: journald gateway y Loki son transports/almacenes; no ofrecen flujos destructivos, doble confirmación ni audit log semántico.
- La compatibilidad de headers entre GitHub y Forgejo permite un único adaptador de write-back de statuses; el artículo citado indica que la API es la misma forma, con distinta URL de instancia.

### Gaps

- No verifiqué el módulo NixOS exacto para Grafana (`services.grafana`) ni para Alloy en esta ronda (sí confirmé `services.loki`).
- No encontré una herramienta autoalojada que ya pinte logs de *trabajos de deploy* con líneas enlazables y niveles/pasos sin configuración a medida.
- No investigué alternativas autoalojadas tipo Axiom (por ejemplo Quickwit/Humio) por falta de fuentes en esta ronda.

---

## Q4. ¿Podrían Gotify, ntfy, Alertmanager, Apprise o Healthchecks reemplazar el futuro subsistema de alertas de muelle (#65)?

### Takeaway

**No reemplazan la lógica de alertas de muelle**, pero sí pueden reemplazar *el canal de entrega* y parte del *detector* si se define la alerta puramente como "este check falló / este ping faltó". La combinación recomendable es: muelle decide **qué** alertar (desde sus propios datos de trabajos, backups y checks) y delega **cómo y dónde** en Apprise o en un webhook de ntfy/Gotify; Healthchecks y Alertmanager cubren casos vecinos (dead man's switch, umbrales de métricas).

### Cited Findings

- **Apprise** es un router de notificaciones: una única URL por destino (`service://credenciales/dirección?params`) y entrega a 80–100+ servicios (Slack, Discord, Telegram, email, Pushover, Gotify, ntfy, PagerDuty, webhooks JSON/XML). Se usa como librería Python, CLI o servidor API. — [Apprise introduction](https://appriseit.com/getting-started); [Apprise Gotify service](https://appriseit.com/services/gotify); [OneUptime: Apprise in Docker](https://oneuptime.com/blog/post/2026-02-08-how-to-run-apprise-in-docker-for-multi-platform-notifications/view)
- Apprise ya es usado por proyectos autoalojados para notificar eventos con enrutamiento por evento/severidad/servicio, cola persistente, reintentos con backoff y cooldown; las URLs son credenciales y no deben loguearse. — [DUMB notifications](https://dumbarr.com/features/notifications); [Borg Web UI notifications](https://docs.borgui.com/notifications)
- Un caso real de consolidación: Alertmanager no habla el JSON de Apprise, así que se interpuso un pequeño transformador (Alertmanager → transformer → Apprise → Discord) para mantener la configuración de Alertmanager estándar. Es exactamente el patrón "adaptador, no reemplazo". — [Consolidating homelab alerting with Apprise](https://vdaluz.com/blog/consolidating-alerting-with-apprise)
- **ntfy**: servidor autoalojado con `ntfy serve`, publicación por `PUT/POST` a un topic, prioridad, tags, `click`, Markdown; en nixpkgs es `ntfy-sh` y **tiene módulo NixOS declarativo** (`services.ntfy-sh.enable`). — [ntfy install](https://docs.ntfy.sh/install); [ntfy docs](https://ntfy.sh/docs/install)
- **Gotify**: servidor push autoalojado con tokens por aplicación, prioridades y Markdown; NixOS expone `services.gotify.enable`, `environment`, `environmentFiles` (para secretos), `stateDirectoryName`. — [Gotify configuration](https://gotify.net/docs/config); [NixOS gotify-server.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/web-apps/gotify-server.nix); [MyNixOS services.gotify.enable](https://mynixos.com/nixpkgs/option/services.gotify.enable)
- **Healthchecks** (módulo NixOS confirmado) cubre "job que no corrió" y "job colgado" con eventos de inicio/éxito/fallo y logs, con 25+ integraciones; es un detector de silencio, no un enrutador de alertas general. — [Self-hosted cron monitoring 2026](https://cronradar.com/blog/self-hosted-cron-monitoring); [NixOS healthchecks.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/web-apps/healthchecks.nix)
- **Gatus** alerta por condiciones sobre checks HTTP/TCP/ICMP/DNS (Slack, PagerDuty, Telegram, email) y puede hacer push-based monitoring; **Uptime Kuma** tiene 90+ integraciones y ventanas de mantenimiento. — [Gatus overview](https://www.linuxlinks.com/gatus-developer-oriented-status-dashboard); [Uptime Kuma vs Gatus](https://www.bitdoze.com/uptime-kuma-vs-gatus/)
- **Alertmanager** enruta, agrupa y suprime alertas de Prometheus (email, Slack, PagerDuty, webhooks) y suele combinarse con ntfy como destino final. — [Building a self-hosted monitoring stack](https://codeshrew.github.io/ai-lab-notes/posts/2026-02-08_self-hosted-monitoring-prometheus-grafana-loki)

### Inferences

- **Complementa (entrega)**: Apprise es el mejor "compatible con el espíritu de muelle" porque es una librería/CLI sin estado obligatorio, con una sola URL por destino y sin proveedor concreto: el módulo NixOS podría exponer una opción `alertTargets = [ "ntfy://..." "gotify://..." ]` y dejar que un helper stdlib-only haga `urllib` POST, sin añadir dependencias runtime (el paquete Python de muelle es sólo stdlib).
- **Complementa (detección)**: Healthchecks puede sustituir parte de #65 para *freshness de backups* y *checks periódicos* si muelle hace ping en cada backup/check; pero la alerta semántica ("el trabajo #123 falló en el paso deploy", "alerta de sitio con 3 fallos consecutivos") sigue siendo responsabilidad de muelle porque sólo él tiene ese estado.
- **No aplica (reemplazo total)**: Alertmanager+Grafana requieren importar las señales de muelle a métricas (un exporter nuevo) y definen umbrales fuera de la configuración Nix de muelle, rompiendo la regla de que la configuración vive en Nix.
- Todas estas herramientas son autoalojables y con módulo NixOS (excepto Apprise como servicio, que se integra por CLI/librería), por lo que encajan con la preferencia del proyecto.

### Gaps

- No verifiqué un módulo NixOS oficial para Apprise ni para el servidor de Apprise; las fuentes muestran despliegue por Docker/CLI.
- No hay evidencia de que Healthchecks o Alertmanager puedan expresar dependencias entre trabajos de muelle (por ejemplo, "alertar si el deploy falló pero el backup está fresco").
- No se cuantificó el coste operativo de ejecutar `sendalerts` + SMTP frente a un simple POST firmado a ntfy.

---

## Q5. ¿Umami/Plausible/Matomo como reemplazo de las propuestas de métricas de muelle y son integrables en NixOS?

### Takeaway

**Sí, pero como complemento, no como reemplazo**: Umami y Plausible tienen módulo NixOS oficial y cubren las propuestas de visitas/páginas/referidores del mockup; Matomo no pude verificarlo en esta ronda. Ninguno mide "salud del despliegue" ni frescor de caché, así que las métricas de caché de WordPress y los checks de Lighthouse (#62) siguen siendo de muelle o de Gatus.

### Cited Findings

- **Umami**: módulo NixOS `services.umami` con `enable`, `package`, `createPostgresqlDatabase`, `settings` (variables de entorno: `APP_SECRET_FILE`, `DATABASE_URL[_FILE]`, `COLLECT_API_ENDPOINT`, `TRACKER_SCRIPT_NAME`, `BASE_PATH`, `DISABLE_UPDATES`, `DISABLE_TELEMETRY`, `HOSTNAME`, `PORT`), credenciales vía systemd credentials y hardening; requiere PostgreSQL (desde 3.0.0, migración desde MySQL). — [NixOS umami.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/web-apps/umami.nix); [Umami env vars](https://umami.is/docs/environment-variables)
- **Plausible**: el manual de NixOS documenta `services.plausible` con `server.baseUrl`, `secretKeybaseFile` y registro cerrado mediante admin sembrado; es una alternativa privacy-friendly a Google Analytics. — [NixOS Manual (Plausible)](https://nixos.org/manual/nixos/stable); [Plausible](https://plausible.io/)
- Umami y Plausible son exactamente la categoría "visitas, páginas, referidores" que el mockup propone para rellenar la pestaña de métricas; no aparecen como módulos que exporten esos datos al JSON de muelle. — [mockup descrito en el encargo]; [Umami docs](https://umami.is/docs/)
- Las comparativas 2026 sitúan a Uptime Kuma/Netdata/Grafana como capas de disponibilidad y recursos, separadas de analítica de visitas. — [Self-hosted monitoring 2026](https://valebyte.com/en/blog/self-hosted-uptime-monitoring-2026-uptime-kuma-and-what-to-run-around-it/)

### Inferences

- **Complementa**: enable de `services.umami` en el mismo módulo NixOS (si el operador lo pide) y enlace desde la pestaña "Metrics" de la UI de muelle; muelle no debería reimplementar un motor de analítica ni almacenar eventos de página.
- **No aplica (reemplazo)**: ni Umami ni Plausible pueden decir cuántas páginas están en caché, cuándo se purgó o si Lighthouse pasó (#62); esos datos salen de nginx/wp-cli y del propio pipeline.
- La opción `COLLECT_API_ENDPOINT`/`BASE_PATH` de Umami permite servirlo tras el mismo proxy con forward-auth sin exponer un proveedor concreto, coherente con el contrato de muelle.

### Gaps

- No confirmé si nixpkgs tiene módulo `services.matomo` ni su estado en 2026.
- No verifiqué si la UI del mockup planeaba incrustar gráficos de Umami vía iframe (con implicaciones de CSP/forward-auth) o sólo enlazar.

---

## Q6. Veredicto: ¿adoptar UI/observabilidad externa o construir la UI propia de muelle?

### Takeaway

**Construir la UI propia (read-mostly, server-rendered, detrás de forward-auth) sigue siendo la decisión correcta para el "dashboard de muelle"; adoptar herramientas externas sólo como complementos para resumen, logs, salud y notificaciones.** Ninguna alternativa consultada puede derivar su autoridad del módulo NixOS ni ofrecer las páginas de detalle y acciones encoladas del mockup sin convertirse en un segundo sistema de verdad.

### Cited Findings

- El contrato de muelle exige que la configuración y el gate sean del operador: `gateVhost`/`indexVhost` se fusionan en los vhosts y **deben proteger sólo `location /`**, mientras `/hooks/` y `/status/` quedan accesibles desde CI; muelle no declara certificados ACME ni DNS, sólo nombra opciones. — [host-contract.md](/home/skolem/src/muelle/docs/src/explanation/host-contract.md)
- El mockup de `feat/55-web-ui-design` (PR #74, borrador; issues #55/#56) es deliberadamente tipo sourcehut: HTML server-rendered, CSS a mano, sin framework, sin modales ni spinners, sin color decorativo, mobile-friendly; read-mostly, con acciones que encolan trabajos. Las fuentes de sourcehut confirman que ese es el espíritu de builds.sr.ht y pages.sr.ht. — [encargo]; [sourcehut](https://sr.ht/~sircmpwn/sourcehut); [builds.sr.ht docs](https://man.sr.ht/builds.sr.ht/)
- Homepage no trae autenticación y recomienda proxy delante; Grafana sí tiene RBAC/OAuth/OIDC/LDAP y alertas, pero requiere provisionar dashboards y un datasource. — [Homepage README](https://github.com/benphelps/homepage); [Grafana/stack overview](https://www.bigiron.cc/guides/grafana-prometheus-influxdb-loki-the-observability-stack)
- La futura identidad de la UI vendrá de headers de forward-auth del proxy, sin proveedor concreto; esto es compatible con cualquier panel que se sirva tras el gate, pero **no** con paneles que gestionan su propia sesión y base de datos (Uptime Kuma) sin una capa adicional.
- El principio de muelle ("dependencia en una dirección: la configuración del operador depende de muelle, nunca al revés; muelle es público y genérico") implica que un panel externo que guarde el estado de trabajos en su propia DB rompería la fuente de verdad. — [AGENTS.md](/home/skolem/src/muelle/AGENTS.md)

### Inferences

**Matriz de decisión**

| Necesidad | Herramienta | Veredicto | Por qué |
| --- | --- | --- | --- |
| Recibir POST firmado HMAC y ejecutar `muelle-receive` | `services.webhook` (adnanh) | **Reemplaza: NO.** Mantener | Ya tiene regla HMAC-SHA256, módulo NixOS y encaja con el contrato de `/hooks/` |
| Ingress detrás de NAT | `gosmee` / `github-relay` | **Complementa** (condicionado) | El contrato ya exige vhost HTTPS reachable desde CI |
| Gateway con reintentos, cola, historial de entregas | Hookdeck / Convoy / Svix | **No aplica** | Hookdeck Gateway es SaaS cerrado; los otros cambian la autoridad; muelle ya tiene spool y worker |
| Origen del evento | GitHub / Gitea / Forgejo | **Complementa** | Compatibilidad `X-Hub-Signature-256` permite un único receptor |
| Barra de resumen (sitios, alertas, backups, trabajos, disco) | Homepage `customapi` / Dashy / Grafana+Infinity | **Complementa** | Consumen `index.json` sin código nuevo, pero no navegan a detalle ni encolan acciones |
| Salud de sitios y certificados | Gatus / Uptime Kuma | **Complementa** | Cubren #61; no entienden trabajos de muelle |
| Freshness de backups / cron | Healthchecks | **Complementa** | Dead man's switch con módulo NixOS; muelle decide qué ping enviar |
| Log tabular con líneas enlazables y pasos | Loki+Grafana / journald gateway | **No aplica como reemplazo** | Son transports; requieren que muelle emita campos y que alguien construya el panel |
| Visibilidad del deploy en el forge | GitHub deployments / commit statuses (Forgejo/Gitea) | **Complementa** | `target_url = {id,url}`; muelle sigue siendo la autoridad |
| Notificaciones | Apprise → ntfy/Gotify/email | **Complementa** | Muelle decide la alerta; Apprise decide el destino sin proveedor fijo |
| Umbrales de métricas / on-call | Prometheus + Alertmanager | **Complementa** | Sólo si se exportan métricas de muelle |
| Analítica de visitas | Umami / Plausible | **Complementa** | Módulo NixOS oficial; sustituye la propuesta de métricas de página, no la de caché/checks |
| Panel integral de "sitios + entornos + trabajos + logs + backups + alertas" | sr.ht, Coolify, Dokku, CapRover, Portainer, Watchtower, Heimdall | **No aplica / no encontrado** | sr.ht es autoalojable pero pesado y sin módulo NixOS; los demás son plataformas de deploy o portales, no observadores de muelle |

**Recomendación concreta para el proyecto**:
1. Mantener `services.webhook` + `muelle-receive` tal cual; no migrar la capa de entrada.
2. Publicar los JSON que ya existen (`index.json`, `/status/<id>`) como superficie de lectura estable; son el "adaptador" que permite a Homepage/Grafana consumir muelle sin acoplamiento.
3. Mantener la UI propia de #56 como **única fuente de verdad visual** y servida bajo el gate; usar headers de forward-auth para identidad.
4. Ofrecer integraciones **opcionales y desacopladas** como módulos separados o helpers: (a) write-back de commit/deployment status, (b) destino de notificaciones vía Apprise/ntfy/Gotify, (c) pings a Healthchecks, (d) módulo opcional `services.umami` para analítica. Cada una debe configurarse desde opciones Nix de muelle, no desde la DB de otra herramienta.
5. No introducir Loki ni Grafana **dentro** de muelle; documentarlos como stack opcional del operador.

### Gaps

- No hay evidencia de que el mockup de #55/#56 haya sido validado con el maintainer frente a la alternativa "sólo Homepage + Grafana"; el encargo indica que es un borrador de PR.
- No pude verificar el estado de mantenimiento 2026 de todas las herramientas listadas (especialmente webhookd, Heimdall, Matomo, n8n/Node-RED y los módulos de terceros).
- No se evaluó el coste de exponer `/status/<id>` a un consumidor externo sin autenticar (el contrato lo deja accesible desde CI): cualquier panel tras el gate deberá leer el índice, no el endpoint de estado, o necesitar un token propio.
