# Alternativas NixOS al subsistema de backups y restauración de muelle

Estado de la investigación: diciembre de 2026. Sin datos del operador. Todas las URLs son públicas. Madurez y hallazgos se indican con la fuente; cuando una fuente es un blog de comparación (no documentación oficial) se marca explícitamente como baja confianza.

## 1. ¿Qué ventajas tiene borgmatic sobre la integración directa con borg y podría reemplazar `muelle.store`/`muelle.backup`?

### Takeaway

borgmatic madura mucho la *orquestación* (config declarativa, hooks, DB dumps, prune/compact/check, healthchecks, multi-repo, break-lock, mount/restore) y encaja bien con NixOS, pero **no reemplaza por sí sola** el flujo de muelle: corre como un único usuario de servicio y no conoce el helper por sitio ni el modo mantenimiento; puede ser un **complemento** si los hooks invocan al helper y se mantiene la frontera `BackupStore`.

### Cited Findings

- borgmatic es "configuration-driven backup software" con cifrado client-side, dumps de bases de datos y múltiples repositorios por configuración; la documentación cubre MariaDB/MySQL/PostgreSQL/SQLite/MongoDB, ZFS/Btrfs, Healthchecks, consistencia, restore, mount, extract y `break-lock` como acciones de primera clase — [borgmatic docs](https://torsion.org/borgmatic/), [actions](https://torsion.org/borgmatic/reference/command-line/actions/). Madurez: proyecto estable con versión 2.x (septiembre de 2026 hay referencias a 2.2.x en la doc).
- Los hooks (`commands:`) desde 2.0.0 permiten `before`/`after` de `action`, `repository`, `configuration`, `everything` y `data_source_dumps`, más `after: error`, filtros `when:` y `states: [finish|fail]`, interpolación de `{repository}`, `{repository_label}`, `{configuration_filename}` y `{error}`, escape automático de shell y "soft failure" con exit 75 para saltar el repositorio actual — [borgmatic command hooks](https://torsion.org/borgmatic/reference/configuration/command-hooks/). Los hooks de error por repositorio y monitorización por repositorio son recientes (#1365, #294) — [borgmatic releases](https://projects.torsion.org/borgmatic-collective/borgmatic/releases), [issue #1365](https://projects.torsion.org/borgmatic-collective/borgmatic/issues/1365).
- Los dumps de MariaDB/MySQL/PostgreSQL se envían **streaming** a borg vía FIFO/runtime directory (sin disco temporal, salvo formatos `directory` e InfluxDB); `--single-transaction` es el default desde borgmatic 2.0.13; se pueden sobreescribir los comandos (`mariadb_dump_command`, `pg_dump_command`, `docker exec ...`) y transportar passwords por pipe/env/file; hay soporte explícito para credenciales `systemd` (`systemd_creds_command`) — [borgmatic databases](https://torsion.org/borgmatic/docs/how-to/backup-your-databases/), [credenciales systemd](https://torsion.org/borgmatic/reference/configuration/credentials/systemd), [configuración](https://torsion.org/borgmatic/reference/configuration/).
- Limitaciones relevantes para muelle: los hooks de DB activan implícitamente `--read-special` (borg puede colgarse con archivos especiales; borgmatic auto-excluye, pero hay casos límite); antes de 1.9.0 había que restaurar con el mismo usuario Unix que creó el archivo; la configuración de borgmatic debe estar incluida en el backup para poder restaurar DB (desde 1.7.15 se incluye sola) — [borgmatic databases, "Limitations"](https://torsion.org/borgmatic/docs/how-to/backup-your-databases/).
- Existe un módulo NixOS `services.borgmatic` en nixpkgs: opciones `enable`, `configurations.<name>` con `repositories` (path/label), `source_directories` y `settings`; también un módulo de home-manager con timer `OnCalendar`, `Persistent = true`, `RandomizedDelaySec` — [searchix services.borgmatic](https://searchix.ovh/options/nixos/services.borgmatic.configurations.%3Cname%3E.repositories.*.path?OptionSet=services&Parents=services&page=2&query=configuration&scoped), [home-manager borgmatic.nix](https://github.com/nix-community/home-manager/blob/master/modules/services/borgmatic.nix).
- El repo muelle ya tiene la separación: ADR 0001 fija `BackupStore` (create/list/info/prune; `mount`/`extract` llegarán) como única frontera de borg en `muelle.store`, y el dump de DB (`muelle.dump`) como paso separable — ADR local: `docs/src/explanation/decisions/0001-decoupling.md`. El host contract exige `muelle-backup` con `CAP_DAC_READ_SEARCH`, credenciales de systemd, spool por sitio y `mariadb-dump` ejecutado por el helper **como usuario del sitio** — [host-contract.md](docs/src/explanation/host-contract.md).

### Inferences

- Un mapeo natural: `before: action when: [create]` → helper entra en mantenimiento; `before: data_source_dumps` o `source_directories` con el spool → dump; `after: action` → sale de mantenimiento; `after: error states: [fail]` → limpieza. Con dos destinos, los hooks `action` se disparan **por repositorio**, así que el modo mantenimiento se alternaría dos veces: conviene un config por sitio con un solo repositorio, o usar `before/after: configuration` con un único repo.
- borgmatic podría sustituir **casi todo** `muelle.store` (borg CLI) y la programación de `muelle-backup`, siempre que el proceso siga corriendo como `muelle-backup` y que los hooks hablen con el socket del helper (`/run/muelle/site/<name>.socket`) en lugar de ejecutar `mariadb-dump` directamente. Si se usan los data source hooks nativos de borgmatic, el dump se ejecutaría con el usuario de borgmatic, **perdiendo** la garantía de permisos/credenciales por sitio del host contract.
- La opción "borgmatic como librería detrás de `BackupStore`" conserva mejor el modelo: muelle sigue decidiendo qué sitios, en qué orden y con qué destinos, y delega create/prune/check/compact/mount/extract. Esto es un cambio de adaptador **interno**, no una ruptura de la interfaz NixOS ni del payload.
- Monitorización por repo y healthchecks son complementos baratos: sustituyen lógica propia de muelle para "resultado" en la UI, pero no deberían convertirse en la fuente de verdad del inventario (`muelle.backup_inventory`).

### Gaps

- No se encontró documentación que confirme si `services.borgmatic` permite fijar `User=` distinto por configuración o exponer `LoadCredential` por sitio sin sobreescribir unidades; haría falta leer el módulo en nixpkgs (`nixos/modules/services/backup/borgmatic.nix`) antes de decidir.
- No se verificó documentalmente el rendimiento de los hooks con cientos de sitios ni el comportamiento exacto de `soft failure` con varios repositorios y un mismo config.
- No se investigó si borgmatic puede expresar la poda `prune = "external"` de forma declarativa sin ejecutar `prune` (la doc lista la acción, pero no se confirmó un flag tipo `skip_prune`).

## 2. Alternativas a borg: restic/resticprofile, kopia, duplicity, tar+age, snapshots ZFS/Btrfs, Snapzilla, restic server, Restic UI

### Takeaway

Todas las alternativas resuelven el *almacenamiento*, pero ninguna aporta el modelo de sitio de muelle. restic + rest-server y kopia son las alternativas serias con soporte en nixpkgs; ZFS/Btrfs es excelente para previews locales pero no sustituye el repositorio cifrado remoto; Snapzilla y "Restic UI" no aparecieron como proyectos verificables en esta búsqueda.

### Cited Findings

- **borg**: cifrado y dedups client-side, compresión lz4/zstd/zlib, acceso remoto eficiente sobre SSH y modo append-only vía `borg serve --append-only`; es la opción más integrada en NixOS (`services.borgbackup.jobs`, wrappers `borg-job-NAME`) — [NixOS borgbackup.nix (26.05)](https://raw.githubusercontent.com/NixOS/nixpkgs/nixos-26.05/nixos/modules/services/backup/borgbackup.nix), [NixOS Wiki Borg](https://wiki.nixos.org/wiki/Borg_backup), [comparativa 2025 (blog, baja confianza)](https://homelabbing.io/guides/best-backup-solutions-2025).
- **restic**: cifrado client-side y dedup; el append-only **no está en el cliente** sino en `rest-server --append-only` (devuelve 403 a borrados/sobrescrituras, excepto `locks`) o en S3 Object Lock; ello implica que `forget`/`prune` los ejecuta el servidor, no el cliente — [rest-server append-only (fuente v0.14.0 analizada)](https://netleverage.com/ffb9917-articles/append-only-backup-account-s3-policy-restic-borg.html), [foro restic:4707](https://forum.restic.net/t/rest-server-append-only-how-to-delete-snapshots/7547), [foro restic:10868](https://forum.restic.net/t/rest-server-repositories-for-some-1000-clients/10868/12). Con repos append-only se recomienda `--keep-within` al hacer `forget` — [restic forget docs](https://restic.readthedocs.io/en/v0.13.0/060_forget.html).
- **kopia**: cifrado client-side, dedup y compresión opcional; protección ransomware mediante S3 Object Lock (retención por objeto) y además un modo "append only" distinto del object lock, compatibles entre sí; la UI no estaba empaquetada en nixpkgs según el issue #300702 (el CLI sí) — [kopia ransomware protection](https://kopia.io/docs/advanced/ransomware-protection), [kopia discourse:3361](https://kopia.discourse.group/t/undelete-snapshots/3361), [nixpkgs issue #300702](https://github.com/NixOS/nixpkgs/issues/300702).
- **duplicity**: módulo NixOS propio `services.duplicity` — [module-list.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/module-list.nix), [opciones](https://search.nixos.org/packages?channel=unstable&query=duplicity) (el enlace search.nixos.org es de paquetes; el módulo está confirmado por module-list). Es alternativa clásica con cifrado GPG e incrementales basados en deltas, **sin dedup global** (inferencia, no confirmada con doc oficial).
- **ZFS/Btrfs**: nixpkgs incluye módulos `services.sanoid`, `services.snapper`, `services.btrbk` y `services.syncoid` — [module-list.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/module-list.nix). borgmatic además sabe hacer data sources ZFS/Btrfs — [borgmatic data sources](https://torsion.org/borgmatic/reference/configuration/data-sources/).
- **tar+age**: no aparece como ecosistema de backups con módulo NixOS ni dedup/inventario en las fuentes consultadas; es composición de herramientas genéricas (gap de investigación, ver más abajo).
- **Rendimiento en sitios WordPress grandes**: las comparativas encontradas se contradicen y son blogs de baja confianza: un benchmark de 6 GB dice que restic generó el repo más pequeño (3,86 GB vs 5,01 borg / 5,02 kopia) y restauró en 14 s frente a 140 s de kopia — [homelabproof](https://homelabproof.com/guides/restic-vs-borg-vs-kopia); otro afirma que borg fue el más rápido y usó menos RAM — [rakibulinux](https://rakibulinux.com/blogs/restic-vs-borg-vs-kopia-backup); en HN se alega que los escaneos de filesystem de restic son lentos y que bupstash superó a borg/kopia — [HN 37528576](https://news.ycombinator.com/item?id=37528576). **No hay benchmark primario reproducible para miles de archivos pequeños de wp-content/uploads**; tratar estos números como anecdóticos.
- **Snapzilla / "Restic UI" / backup preview SaaS**: no se encontraron fuentes oficiales verificables para Snapzilla en la búsqueda; sí aparece WP Maintain, producto comercial que restaura un backup a un entorno aislado para previsualizarlo — [WP Maintain backup preview](https://wpmaintain.com/feature/backup-preview) — y open-backup-ui, dashboard comunitario con "preview before restoring" para formatos de correo/documentos — [open-backup-ui](https://github.com/jorgedlcruz/open-backup-ui).

### Inferences

- Conmutar el back-end exige escribir un segundo adaptador de `BackupStore`; ADR 0001 dice explícitamente que borg se mantiene acoplado **hasta que exista un segundo usuario real**, así que cambiar a restic/kopia "porque sí" contradice el ADR. La comparación debe traducirse en un adaptador con pruebas de paridad (create/list/info/prune/mount/extract) antes de cambiar el default.
- restic encaja peor con el modelo de muelle de "el host poda los destinos que posee": con rest-server append-only, el cliente **no puede** podar; haría falta un servicio en la máquina de confianza (equivalente funcional a `prune = "external"`).
- kopia requiere más trabajo en NixOS (sin módulo first-class, UI sin paquete), pero su object lock es una garantía de inmutabilidad más fuerte que el append-only de borg 1.x.
- ZFS/Btrfs complementan: instantáneas locales + `zfs send/recv` incremental pueden reducir mucho el tiempo de copia de un WordPress grande, pero no sustituyen cifrado client-side ni el inventario por sitio; además una snapshot de FS no es por sí sola un dump DB consistente.
- tar+age es "no aplica" como reemplazo: sin dedup, sin inventario consultable y sin restore selectivo montable.

### Gaps

- Sin benchmarks primarios y reproducibles para WordPress con muchos archivos pequeños: no se puede afirmar cuál deduplica mejor "en la práctica" en el dominio de muelle.
- No se verificó el estado real de Snapzilla ni de un proyecto llamado "Restic UI" en 2026; tampoco si resticprofile tiene módulo NixOS (se buscó el ecosistema, no el paquete).
- No se confirmó si restic/zfs/kopia exponen una API de "info por snapshot" equivalente a `borg info` para la tabla de la UI (tamaño, edad, resultado) sin parsear CLI.

## 3. ¿Existen módulos NixOS maduros que ya resuelvan programación, credenciales y poda, y cómo se integran con el registry de muelle?

### Takeaway

Sí: `services.borgbackup`, `services.borgmatic`, `services.restic` y `services.duplicity` resuelven programación/poda/credenciales genéricas; `services.mysqlBackup` cubre solo dumps DB. Ninguno conoce los "sites" de muelle: la integración correcta es **derivar los jobs del mismo attrset Nix** (una sola tabla), no mantener dos configuraciones.

### Cited Findings

- `services.borgbackup.jobs` es un attrsOf submódulos que crea un wrapper `borg-job-NAME`; documentación oficial en el módulo `nixos/modules/services/backup/borgbackup.nix` — [raw nixos-26.05](https://raw.githubusercontent.com/NixOS/nixpkgs/nixos-26.05/nixos/modules/services/backup/borgbackup.nix), [NixOS Wiki](https://wiki.nixos.org/wiki/Borg_backup).
- `services.restic.backups` es attrsOf submódulos con opciones de timer, repositorio y `rclone` — [raw nixos-25.11](https://raw.githubusercontent.com/NixOS/nixpkgs/nixos-25.11/nixos/modules/services/backup/restic.nix), [wiki Restic](https://wiki.nixos.org/wiki/Restic).
- `services.borgmatic.configurations.<name>` con `repositories` y `source_directories`, y `services.borgmatic.settings` — [searchix](https://searchix.ovh/options/nixos/services.borgmatic.configurations.%3Cname%3E.repositories.*.path?OptionSet=services&Parents=services&page=2&query=configuration&scoped). El módulo de home-manager muestra el patrón de timer/systemd service — [home-manager](https://github.com/nix-community/home-manager/blob/master/modules/services/borgmatic.nix).
- `services.mysqlBackup` existe en nixpkgs (`nixos/modules/services/backup/mysql-backup.nix`), usuario por defecto `mysqlbackup`, usa `mariadb-dump` en versiones nuevas de MariaDB — [mynixos](https://mynixos.com/nixpkgs/option/services.mysqlBackup.enable), [módulo](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/backup/mysql-backup.nix). En muelle, `registerMysqlBackup` está **deprecado** y se elimina en muelle 5 — [host-contract.md](docs/src/explanation/host-contract.md).
- No aparece `services.kopia` en el `module-list.nix` oficial consultado; solo configuraciones propietarias de terceros — [module-list.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/module-list.nix), [ejemplo de módulo kopia externo](https://forge.light.kow.is/kowis-projects/nixos-configuration/src/branch/main/modules/kopia-backup.nix).
- Ejemplos reales de derivación desde Nix: la comunidad genera `borgmatic` desde `lib.mapAttrs'` y fija `timerConfig = { OnCalendar = "daily"; Persistent = true; }` junto a `pruneOpts` — [NixOS backup story](https://kanthi.in/books/html/NixOS/content/07-ops-and-fleet/13-backups.html).

### Inferences

- La integración idiomática sería `lib.mapAttrs'` sobre `config.services.muelle.wordpress.sites` para producir `services.borgbackup.jobs.<site>` o `services.borgmatic.configurations.<site>`, con `repositories` derivado de `services.muelle.backups.destinations` y credenciales referenciadas por `LoadCredential` desde las mismas opciones. Así se preserva la **unicidad de la tabla Nix** que exige el diseño de muelle.
- Los módulos estándar no saben nada de: helper como usuario del sitio, socket en `/run/muelle/site`, `.maintenance` de wp-cli, ni del spool `/var/lib/muelle-backup-spool/<site>`. Por tanto " usar `services.borgbackup`" tal cual **rompe** el host contract: el dump lo haría root/otro usuario y sin modo mantenimiento.
- Para muelle estos módulos son una fuente de *patrones* (timers `Persistent`, unidades por sitio, `LoadCredential`, wrappers por job) y una opción de delegación parcial, no un reemplazo drop-in.
- `services.mysqlBackup` ya está en el camino de salida de muelle (deprecado → eliminado en v5); reintroducirlo como "solución de backups" sería un paso atrás.

### Gaps

- No se leyó el código completo de los módulos para verificar qué opciones de `LoadCredential`, `User=` y `prune` exponen exactamente en nixpkgs 26.11 (la rama citada es 26.05/25.11).
- No se encontró evidence de un módulo NixOS que modele "sites" con un helper por sitio y haga backups; es un patrón específico de muelle.

## 4. Restauración y previews: montar un archivo y servirlo como entorno efímero

### Takeaway

Existen primitivas sólidas (`borg mount`, `borgmatic mount`, `restic mount`, `kopia mount`, clones ZFS), pero **no** una herramienta lista que combine "backup → entorno efímero → capturas comparadas con el backup anterior → restore con doble confirmación". Esa capa es de muelle.

### Cited Findings

- borgmatic expone acciones `mount`, `umount`, `extract`, `restore`, `export-tar`, `browse`, `diff` y `break-lock` — [borgmatic actions](https://torsion.org/borgmatic/reference/command-line/actions/); borgmatic `restore` reemplaza bases de datos de forma destructiva y permite elegir `--archive`, `--repository`, `--database`, `--hostname` — [borgmatic databases](https://torsion.org/borgmatic/docs/how-to/backup-your-databases/).
- restic permite montar el repo como FUSE (`restic mount`) — [restic forum](https://forum.restic.net/t/permissions-using-mount-to-restore-via-rsync/5786), [comparativa de comandos](https://vpssnaps.com/learn/linux/restic-vs-borg-vs-kopia) — y Kopia ofrece mount FUSE y KopiaUI — [misma comparativa](https://vpssnaps.com/learn/linux/restic-vs-borg-vs-kopia). Verificar soporte FUSE dentro de unidades systemd queda como gap.
- WP Maintain ofrece comercialmente "restore into an isolated preview environment" — [WP Maintain](https://wpmaintain.com/feature/backup-preview). open-backup-ui permite previsualizar antes de restaurar (correo, PDF, imagen, texto) — [open-backup-ui](https://github.com/jorgedlcruz/open-backup-ui). Ninguno es un módulo NixOS ni compara capturas de pantalla.
- muelle ya tiene el diseño de previews por slot (`<slot>-<site>.<domain>`) y el gate/nginx descritos en el host contract — [host-contract.md](docs/src/explanation/host-contract.md). El ADR 0001 prevé explícitamente que `mount` y `extract` llegarán a `BackupStore` — [ADR 0001 (local)](docs/src/explanation/decisions/0001-decoupling.md).

### Inferences

- La forma menos acoplada de implementar previews es: `BackupStore.mount(archive) -> path`, copiar/clonar a un directorio efímero por slot, arrancar el stack del sitio contra ese directorio y un DB restaurada en un esquema temporal, y publicar bajo el subdominio del slot. ZFS/Btrfs clones hacen esto especialmente barato si el filesystem del sitio está en ZFS/Btrfs.
- Las capturas comparadas con el backup anterior requieren un *render* determinista del sitio; ninguna herramienta de backup lo ofrece. Es lógica de muelle (o de un servicio de screenshot separado), no del store.
- El restore con doble confirmación es una garantía de UI/API; externalizarlo a borgmatic (`borgmatic restore` es destructivo) aumentaría el riesgo si se expone directamente.
- "Abrir como preview" debe usar el mismo adaptador que el restore para garantizar que lo que se ve es lo que se restauraría; de ahí que `mount`/`extract` pertenezcan a `BackupStore`.

### Gaps

- No se investigó ningún proyecto self-hosted que compare screenshots entre backups (issue #59/#60/#67 de muelle); solo productos SaaS genéricos.
- Sin verificar permisos FUSE (`/dev/fuse`, `PrivateDevices`, `RestrictSUIDSGID`) en las unidades systemd de muelle para `borg mount`/`restic mount`.
- Sin datos sobre cómo montar un backup de DB consistente sin ejecutar el dump incluido (los dumps de borgmatic quedan bajo `borgmatic/` al extraer).

## 5. Repository locked y coerción append-only en las alternativas

### Takeaway

El bloqueo del repo es inherente a todos los formatos y se resuelve con comandos de unlock/break-lock **bajo supervisión**; la inmutabilidad real depende del servidor/almacenamiento, no del cliente. borg 1.x `--append-only` es más débil de lo que parece; rest-server y kopia+Object Lock coercen mejor.

### Cited Findings

- Borg tiene locks de caché (`~/.cache/borg/REPOID/lock.*`) y del repositorio (`repository/lock.*`); `borg break-lock` existe, pero la guía de BorgUI advierte: no romper locks a ciegas, primero confirmar que no hay backup/restore/check/prune/compact/mount ni otro proceso externo usando el repo — [borg internals](https://github.com/borgbackup/borg/blob/1.0.7/docs/internals.rst), [BorgUI troubleshooting](https://docs.borgui.com/troubleshooting). borgmatic incluye la acción `break-lock` — [borgmatic actions](https://torsion.org/borgmatic/reference/command-line/actions/).
- `borg serve --append-only` "solo afecta a la estructura de bajo nivel; delete/prune siguen permitidos" — [borg serve 2.0.0b15 docs](https://borgbackup.readthedocs.io/en/2.0.0b15/usage/serve.html); hay un issue abierto para reject explícito de delete/prune con clave append-only — [borg issue #7645](https://github.com/borgbackup/borg/issues/7645), [borgbase feedback](https://feedback.borgbase.com/posts/28/reject-delete-and-prune-commands-for-append-only-repos). El host contract de muelle ya advierte que con borg 1.x un prune posterior con clave de acceso total vuelve permanentes las eliminaciones de una sesión append-only y recomienda revisar el transaction log.
- rest-server `--append-only` devuelve 403 ante cualquier delete que no sea `locks`; el cliente pierde `forget`/`prune`, que pasan a ejecutarse en el servidor — [análisis del source v0.14.0](https://netleverage.com/ffb9917-articles/append-only-backup-account-s3-policy-restic-borg.html), [foro restic](https://forum.restic.net/t/rest-server-append-only-how-to-delete-snapshots/7547). Con append-only, usar `--keep-within` en `forget` — [restic docs](https://restic.readthedocs.io/en/v0.13.0/060_forget.html).
- kopia ofrece Object Lock de S3 (retención por objeto) y un modo append-only separado, combinables — [kopia docs](https://kopia.io/docs/advanced/ransomware-protection), [kopia discourse](https://kopia.discourse.group/t/undelete-snapshots/3361); el repositorio recomienda `rustic` para quien necesita un modo append-only puro sin locks — [kopia discourse 2550](https://kopia.discourse.group/t/kopia-malware-and-object-locks/2550.md).
- muelle ya codifica la política: `borg serve --append-only --restrict-to-path` en `authorized_keys`, `prune = "external"` y poda desde máquina de confianza — [host-contract.md](docs/src/explanation/host-contract.md).

### Inferences

- Un `break-lock` automático en muelle sería peligroso: podría romper un lock legítimo durante el backup serial de sitios o el inventory timer. Debe ser una acción explícita de admin con confirmación, equivalente al "doble confirmación" del restore.
- Con restic/rest-server, la coerción es **más fuerte** que con borg 1.x (el cliente no puede borrar), pero obliga a mover la poda fuera del host — la misma decisión que muelle ya tomó con `prune = "external"`, así que el cambio es conceptualmente suave.
- Con kopia+Object Lock la garantía es de almacenamiento (retención), no de credenciales SSH; requiere backend S3 compatible, que el host contract actual no asume.
- Los tres enfoques requieren que la clave de poda/política de retención viva en otro sitio; cualquier solución que la deje en el host comprometido pierde la garantía.

### Gaps

- No se verificó el comando exacto de unlock de restic (`restic unlock`) con documentación oficial en esta sesión.
- No se consultó el comportamiento de locks de kopia ni de ZFS `zfs hold` como mecanismo de inmutabilidad.

## 6. Veredicto: qué reemplaza, qué complementa y qué NO puede reemplazar una herramienta externa

### Takeaway

Una herramienta externa puede reemplazar el **almacenamiento y la orquestación**, pero no el **contrato de sitio** de muelle (helper como usuario del sitio, modo mantenimiento, dump consistente, unicidad de la tabla Nix). El cambio recomendado es un segundo adaptador `BackupStore`, no sustituir muelle por borgmatic/restic.

### Cited Findings

- ADR 0001: borg sigue acoplado hasta segundo adaptador real; `BackupStore` es la frontera; `muelle.dump` es separable — [ADR 0001 (local)](docs/src/explanation/decisions/0001-decoupling.md).
- Host contract: usuario `muelle-backup` + `CAP_DAC_READ_SEARCH`, credenciales systemd, spool por sitio, `mariadb-dump` vía helper como usuario del sitio, repositorios inicializados por el operador, append-only externo — [host-contract.md](docs/src/explanation/host-contract.md).
- borgmatic cubre create/prune/compact/check/mount/restore/break-lock, multi-repo, hooks, healthchecks y credenciales systemd — [borgmatic docs](https://torsion.org/borgmatic/), [hooks](https://torsion.org/borgmatic/reference/configuration/command-hooks/).
- restic/kopia/duplicity tienen módulos NixOS o paquetes (kopia solo CLI), pero no modelan sites ni helpers — [module-list.nix](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/module-list.nix), [nixpkgs #300702](https://github.com/NixOS/nixpkgs/issues/300702).

### Inferences

**Reemplaza (con adaptador nuevo):**
- `muelle.store` → borg CLI por `borgmatic` (misma tecnología, capa superior) o por un adaptador `ResticStore`/`KopiaStore` que implemente create/list/info/prune/mount/extract.
- La programación y chequeos de `muelle-backup`/`muelle-prune` → timers de `services.borgbackup`/`services.borgmatic`/`services.restic` **si** se generan desde el registry de muelle.
- `borg mount`/`extract` → equivalentes de restic/kopia/ZFS dentro del puerto `BackupStore`.

**Complementa:**
- borgmatic como orquestador invocado por muelle (hooks → helper, healthchecks, `check`, `compact`), manteniendo `muelle-backup` como usuario de ejecución.
- rest-server / S3 Object Lock / clave append-only dedicada para reforzar la inmutabilidad; policy de retención fuera del host.
- ZFS/Btrfs snapshots y clones como acelerador local y entorno de preview efímero.
- WP Maintain / open-backup-ui como ideas de UX de preview (no como dependencias del módulo).

**No aplica / no puede reemplazar sin perder garantías:**
- El helper por sitio ejecutándose como usuario del sitio y hablando por socket: ninguna herramienta de backup lo provee; es muelle quien lo define.
- El modo mantenimiento vía wp-cli y el spool por sitio: borgmatic podría *llamarlos* con hooks, pero no los entiende ni los coordina; un dump nativo de borgmatic con otro usuario rompe el host contract.
- La unicidad de la tabla Nix (registry → jobs → credenciales → inventario): los módulos estándar requieren un attrs separado; hay que derivarlos desde `services.muelle.*`.
- `muelle.backup_inventory` y la UI de backups (edad/tamaño/resultado), la comparación de capturas con el backup anterior y el restore con doble confirmación: ninguna herramienta externa ofrece esto acoplado a sites/previews de muelle.
- La política `prune = "external"`: las herramientas pueden ayudar a hacerla cumplir, pero no pueden decidir por muelle qué destinos posee el host.
- `services.mysqlBackup`: ya deprecado en muelle; no es sustituto del dump consistente del helper.

### Gaps

- No hubo suficiente evidencia para recomendar un back-end concreto como *default* de muelle; la recomendación es conservar borg y construir el segundo adaptador solo con un usuario real (ADR 0001).
- Falta validar con nixpkgs 26.11 el detalle de opciones de `services.borgmatic` y si permite preservar `User=`/credenciales por configuración sin sobreescribir unidades.
