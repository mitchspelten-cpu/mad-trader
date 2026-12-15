# MAD Trader | Home server readiness

Task 009.1 assessment. No installation, target login, LAN listener, payment integration, Home Assistant setup or continuous trading is authorized. The commands below are a proposal for a separately approved offline trial.

## Decision and evidence

**A 4 GB host is a reasonable trial candidate with one lightweight container, a prebuilt UI and no other guest.** Memory pressure, Linux compatibility and recovery must be measured on the actual machine before relying on it. Upgrade to 8 GB before sharing the machine. Keep the Mac as the primary review environment until then.

The owner reports a Dell Wyse 5070 Slim, four-core Pentium Silver J5005, x86-64, Ethernet and a 120 GB SSD. [Intel's J5005 specifications](https://www.intel.com/content/www/us/en/products/sku/128984/intel-pentium-silver-j5005-processor-4m-cache-up-to-2-80-ghz/specifications.html) list VT-x, EPT and an 8 GB memory ceiling. Verify the actual firmware settings, compatible modules, detected memory, NIC, thermals and SSD health. [Proxmox requirements](https://www.proxmox.com/en/products/proxmox-virtual-environment/requirements) reserve at least 2 GB for the OS and services in addition to guest memory, with extra needs for ZFS or Ceph. A single SSD has no redundancy. Keep separate verified backups.

### Mac measurements, not Dell results

A single development run on macOS arm64 used CPython 3.12.14 with Uvicorn, one isolated catalog and the same seven recordings. Sampled resident memory and macOS ps CPU for the server and its descendants at roughly 0.25 to 0.35 second intervals. CPU 100% is approximately one core. RSS can double count shared pages. Sampling can miss transient peaks. Browser, OS, frontend builds and the external sampler are excluded.

| Phase | Duration | Samples | Median / peak RSS (MiB) | Median / peak CPU (%) |
|---|---:|---:|---:|---:|
| Idle after first health response | 5.29 s | 18 | 61.62 / 61.62 | 0.1 / 61.9 |
| Dashboard API requests | 6.34 s | 18 | 82.73 / 87.52 | 16.85 / 31.9 |
| Bounded simulation | 17.09 s | 59 | 135.75 / 137.70 | 4.4 / 56.3 |
| Learning Lab | 14.85 s | 55 | 150.73 / 161.58 | 98.3 / 100.3 |

Time from launcher invocation to first healthy response was about 0.60 s. Early idle CPU includes startup. The dashboard probe repeatedly read the AI Agents snapshot, productivity and catalog. The simulation includes intentional pacing and ended with a verified halt. Research completed. Expect different runtimes on the J5005. Repeat with representative retention, concurrent browser use and backups.

The seven source projections occupied 2,417,174 payload bytes in SQLite. The fresh catalog occupied 2,453,504 bytes. After the two runs it occupied 3,858,432 bytes plus an 802,816-byte simulation ledger. Store growth also includes temporary research ledgers, WAL or journal files, run history, logs and backups. These observations cannot establish long-term retention cost. The Mac development installation measured about 274 MiB including local Node tooling, approximately 30 MiB for the Python environment and 118 MiB for the web workspace including dependencies. Production web assets occupied about 276 KiB on disk. Building on the Mac avoids Node, npm, TypeScript, Playwright and native JS build tooling on the server.

### Suggested starting limits, subject to observation

| Host | MAD Trader unprivileged Debian LXC | Other workload | Host and headroom |
|---|---|---|---|
| 4 GB | 1 GiB limit, two visible cores, CPU quota equivalent to one core, one job, 16 GiB root volume | None | Leave roughly 3 GB outside the container, including at least 2 GB for OS/services |
| 8 GB | Start at 2 GiB and two cores. Allow up to approximately 3 GB after measuring | Future separate Home Assistant VM approximately 3 GB and two vCPUs | Initially about 3 GB. At nominal 3 + 3 + 2 there is no spare allowance for reserved memory or VM overhead |

Prefer a simple local ext4/LVM layout. Avoid heavy storage services on this host. Allow a small emergency swap cushion only if appropriate, never budget normal work against swap. Run one bounded worker and skip heavy research during backups. Start with alerts for sustained memory above 80% of the limit, swap growth, OOM events, persistent CPU saturation, high storage latency and less than 20% free disk. Pause new jobs on pressure. Inspect host available memory, cgroup memory.current and memory.events, CPU throttling, SSD wear, disk usage and restore duration before increasing limits. If the 4 GB trial swaps under a single interactive load, defer research and upgrade.

## Compatibility and preparation

1. Owner installs Proxmox separately. Verify installation media, existing data backups, BIOS virtualization, local console and recovery access, Ethernet, time synchronization, DNS, a reserved management address and an isolated admin network. Apply updates. Configure host firewall rules from the console to avoid locking out management.
2. Use a supported amd64 Debian LXC template, unprivileged UID mapping, no nesting, no hardware passthrough and no privileged host mounts. Give the app its own local persistent volume with container-visible ownership. Keep backups off the device. Verify backup inclusion explicitly for every mount. Do not share a writable SQLite file over a network.
3. The app uses Bash, POSIX file locking, process spawning, SQLite with JSON functions, timezone data and FastAPI. The launcher assumes a Mac directory if MAD_HOME is unset. Set an absolute external path on Linux. Uvicorn serves static assets on loopback. A non-root user must own writable data and have read-only access to the release. Test Python subprocess admission, file locks, Unicode, DNS-independent startup and timezones inside the actual container.
4. **Interpreter gate.** The project requires Python 3.12. [Debian 13's default python3](https://packages.debian.org/trixie/python3) is 3.13. Provision a maintained, verified 3.12 build separately, including venv, pip, SSL and SQLite. Never replace the OS interpreter. [PyPI lists a CPython 3.12 manylinux x86-64 wheel](https://pypi.org/project/pydantic_core/2.50.5/) for the pinned native pydantic-core. Verify the entire wheel set and supported hashes on a matching staging system. The Linux installation has not been exercised.
5. The frontend build uses standalone Node 22.22.0 and npm 11.6.2 here. Only copy the generated static dist directory. Never copy a Mac virtual environment, node_modules, browser profile or native binary. [Python's venv documentation](https://docs.python.org/3/library/venv.html) explains why virtual environments must be rebuilt. Run the full tests on a matching Linux staging machine with build tooling and Chrome before approval.

## Proposed installation after approval

As the container administrator, install prerequisites and create a dedicated local user. These are sample paths. The verified Python 3.12 installation is a separate prerequisite.

```bash
apt-get update
apt-get install --no-install-recommends bash ca-certificates git sqlite3 tzdata curl
adduser --system --group --home /var/lib/mad-trader madtrader
install -d -o madtrader -g madtrader -m 0700 /var/lib/mad-trader
install -d -m 0755 /opt/mad/releases
```

On a trusted build machine with dependencies installed, check out the approved commit in a clean release checkout. Build and archive the UI with a signed or independently authenticated manifest. Transfer only reviewed artifacts via a separately approved channel.

```bash
bash web/mad build
tar -C "${MAD_HOME:-$HOME/Library/Application Support/MAD Trader}/web" -czf /tmp/mad-ui.tgz dist
shasum -a 256 /tmp/mad-ui.tgz
git rev-parse HEAD
```

For the container, stage the published source as an administrator. Supply the approved full commit via RELEASE and compare it with the independently reviewed hash. Use a trusted local Git bundle when network installation is disallowed. Verify UI provenance and archive paths before extraction.

```bash
set -eu
: "${RELEASE:?approved full commit required}"
git clone --branch task-009-interactive-application --single-branch https://github.com/mitchspelten-cpu/mad-trader.git "/opt/mad/releases/$RELEASE"
cd "/opt/mad/releases/$RELEASE"
git checkout --detach "$RELEASE"
test "$(git rev-parse HEAD)" = "$RELEASE"
```

As madtrader, from the checked release, create a fresh Linux environment. The example uses an approved offline wheelhouse and prebuilt UI staged read-only under /opt/mad. Verify checksums separately. Use the record command only when explicitly preparing a new synthetic catalog with the service stopped.

```bash
set -eu
umask 077
export MAD_HOME=/var/lib/mad-trader
/opt/python312/bin/python3.12 -m venv "$MAD_HOME/venv"
py="$MAD_HOME/venv/bin/python"
"$py" -m pip install --no-index --only-binary=:all: --find-links=/opt/mad/wheels -r web/requirements.lock
"$py" -m pip check
"$py" -c 'import sqlite3,zoneinfo; print(sqlite3.sqlite_version,zoneinfo.ZoneInfo("Europe/Amsterdam")); print(sqlite3.connect(":memory:").execute("select json_valid(?)",("{}",)).fetchone())'
mkdir -p "$MAD_HOME/web"
tar -xzf /opt/mad/mad-ui.tgz -C "$MAD_HOME/web"
PYTHONPATH="$PWD/web/offline" "$py" -B -m unittest discover -s tests
bash web/mad record
bash web/mad start
```

Check from a second console **inside the container** with `curl --fail http://127.0.0.1:8765/api/v1/health`. Verify catalog identities, hashes, no running workers and no unexpected writable paths. The service is intentionally unreachable from a normal LAN browser. Current local use requires a browser in the same network namespace. A headless container can support a console smoke test only until an access design has been reviewed.

## Security and operations gates

- Keep Proxmox management restricted to approved administrators. Default-deny inbound guest traffic including 8765, restrict egress, avoid router port forwards and never publish this application directly. Keep separate firewall policy and storage for the future VM.
- Loopback Host and exact browser Origin checks, the JSON command header and payload bounds prevent some accidental cross-origin commands. They provide no authenticated operator identity. A future option is an authenticated private VPN with device controls and a same-origin access gateway in front of loopback. Require MFA, per-action authorization, CSRF defenses, trusted proxy boundaries, TLS, session expiry, audit and tested immediate stop access. Review Host and Origin handling end to end before enabling any path. Do not simply forward the port or broaden the allowlist. No credentials in Git, browser storage, reports or logs. Isolate future secrets by service and rotate independently.
- Dependency pins give reproducibility, not a vulnerability assessment. Before LAN use, review upstream advisories and licenses, verify Python wheels against hashes, scan npm lock and release artifacts, stage upgrades and retest. No model or broker service is configured. Future models would use separately approved and budgeted external APIs. No local LLM is budgeted.
- A future service supervisor may start the web process with a dedicated user, explicit MAD_HOME, private umask, read-only release, strict write paths and CPU, memory, process and storage limits. Require bounded retry, health probes and enough shutdown time for the single worker. Never schedule record, simulation or research on boot. Rotate sanitized logs and monitor restart loops, database growth and overdue backups.
- Before a cold backup, block new jobs and reconcile or halt any active simulation. Require a matching durable receipt. Stop the service gracefully, verify worker exit and copy the complete application database set with any journals and release manifest to encrypted independent storage. For example, with the service stopped, use `tar -C "$MAD_HOME" --exclude=venv --exclude=web --exclude=bin --exclude=npm -czf "$BACKUP/mad-data.tgz" .` with BACKUP pointing to a protected external destination. Verify archive checksum and perform a restore drill. [SQLite's backup API](https://www.sqlite.org/backup.html) supports per-database snapshots, but cross-database recovery still needs a coordinated checkpoint.
- After power loss, treat interrupted work as unconfirmed. Verify SQLite integrity, active reservations, audit chains, stop receipts and newest independent checkpoints before admitting any new activity. Restoring an older backup must never silently undo a stop. If newer state cannot be ruled out, quarantine and require operator reconciliation. Internet loss must not impair local stops. Future external inputs become stale, block exposure, reconcile before reconnecting and never replay uncertain commands automatically.
- Before an update, back up and stage a separate immutable commit, compatible environment and paired UI. Test with a disposable copy. During maintenance switch components together, check health, all seven digests and durable stop behavior. Roll back to the prior matching release and runtime with compatible data. If schema restoration is required, restore into a new isolated directory, verify each database with `PRAGMA integrity_check`, reconcile against newer activity and keep writes disabled until explicit approval. Never combine unrelated database generations.

**Decision gate.** Linux staging, RAM testing, operator authentication, secure access, independent recovery checkpoints and a successful restore drill are outstanding. No public deployment or automatic trading restart is approved.

## Task 010 | Staging procedure only

No guest was created. No system service or network gateway was installed. The probe passed on macOS arm64 with Python 3.12.14 and SQLite 3.53.1. Linux amd64, LXC controls, Caddy, systemd units, encrypted storage, pressure behavior and power loss require a separate staging review.

### Reproducible staging plan

1. After approval, provision the unprivileged Debian amd64 guest with two visible CPU cores, one core of quota, 1 GiB RAM and 16 GiB storage. Use a private volume for state and an independently retained witness volume. On the 8 GB host begin at 2 GiB and remeasure before changes. Reserve host and future Home Assistant capacity. No local LLM.
2. On a separate trusted build machine use a verified pinned uv executable and its managed CPython release. Record the uv version, binary checksum, interpreter build checksum, Python patch, wheel hashes and Git revision in the release inventory. Install Debian timezone data and the native runtime libraries required by that build. Do not change /usr/bin/python3. The following candidate commands require verification on Debian. Reject an unavailable or unverified artifact. Build the wheelhouse on matching Linux amd64, never macOS.

```sh
export UV_PYTHON_INSTALL_DIR=/opt/mad/python
uv python install 3.12.14 --no-bin
uv venv --managed-python --python 3.12.14 /opt/mad/venv
uv pip install --python /opt/mad/venv/bin/python --no-index --find-links /opt/mad/wheels -r web/requirements.lock
uv pip check --python /opt/mad/venv/bin/python
```

3. Use a locked non-login account named mad-trader. Keep /opt/mad/current, the interpreter, venv and release artifacts root owned. Make /var/lib/mad-trader and /var/lib/mad-witness private to that account, mode 0700. Set MAD_HOME and MAD_WITNESS to those two distinct absolute paths. Never snapshot the witness together with the guest. Keep an independent record of the latest verified witness and release. A co-restored witness cannot detect rollback.
4. Build using the pinned web lockfile on a trusted builder. Transfer only the verified contents of MAD_HOME/web/dist plus the Python release. Verify the manifest against an independent digest before staging. Mount static files read-only at /var/lib/mad-trader/web/dist. No Node runtime, native node_modules or Mac environment is needed by the service. Enroll from the private service terminal with /opt/mad/venv/bin/python -B -m mad_trader.app.auth. Run the same interpreter with -m web.deploy.probe as that identity. Require successful SQLite, native extension, timezone, lock, spawn and private directory checks. Repeat offline tests and all digest checks on matching staging hardware.
5. Inspect web/deploy/mad-trader.service and mad-check.service with systemd-analyze verify and verify mad-check.timer. Check cgroup and network restriction support inside the container. Stop staging on missing isolation. The timer checks session service availability, disk headroom and cgroup memory events. Alert on failures, memory.high activity, OOM events and less than 1 GiB free. It cannot certify execution health. Limit journald to 100 MiB and seven days on a dedicated guest. Confirm rotation, disable request body and access logs, and inspect failure logs before use. Verify SIGINT handling, restart throttling and the durable stop under actual power interruption.
6. Review web/deploy/Caddyfile separately. Use private DNS mad.home.arpa, a trusted internal CA, private interface binding and an allowlist firewall restricted to the owner's approved devices. No public DNS, port forwarding or direct client access to Uvicorn. Run Caddy separately on the same guest. Gateway mode requires the exact HTTPS Origin on commands and Secure host-only cookies. Deny direct access even on the LAN. Verify certificate renewal, Host rejection, CSRF, revocation and log redaction before any activation.

### Cold backup and restore drill

Stop the service and all writers. Check independent risk receipts, reconcile all reservations and record the current external witness, authenticated configuration, release SHA, artifact manifest and latest command evidence independently. Keep the backup decryption key offline. Use a public RSA encryption certificate, a private scratch filesystem and umask 077. No private key belongs on the guest. The following commands illustrate separate backup and verification hosts.

```sh
python -B -m mad_trader.app.backup save "$ARCHIVE" "$PUBLIC_CERT" "$RELEASE_SHA"
python -B -m mad_trader.app.backup verify "$ARCHIVE" "$EXPECTED_SHA256" "$OFFLINE_KEY" "$RELEASE_SHA" "$NEW_DIRECTORY" "$LATEST_TIP"
```

The save command requires exclusive locks and a terminal or unconfigured workspace. It uses SQLite backup for each database, removes sessions, preserves the owner verifier and preferences, hashes snapshots and encrypts the archive with OpenSSL CMS AES-256. Store ciphertext on independent media. Authenticate the printed SHA-256 through separate trusted storage. CBC encryption alone does not authenticate a backup. Use none for LATEST_TIP only for a verified never-configured workspace. Never take the expected tip or ciphertext digest from the restored archive. Preserve service definitions, configuration and static release separately. Do not copy session keys, private certificates or runtime environments.

Verification requires a new directory. It enforces release and tip checks, file hashes and SQLite integrity. A QUARANTINE marker blocks application startup. Never overwrite current state. Independently compare every ledger, instruction, command and receipt with newer evidence, including work after the backup. Missing evidence, missing witness, incomplete restore or newer activity requires continued quarantine. Preserve the newer halt. No automatic release from quarantine is implemented. Roll back application artifacts only with a compatible verified schema, a fresh cold backup and separately approved recovery. Re-enroll or revoke compromised identity material under independent review. The automated test exercises ephemeral keys, integrity, stale tip rejection and quarantine on macOS. No disaster recovery or private network deployment is certified.
