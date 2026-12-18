# 4. Use Authentik as the OIDC provider, on a dedicated `core` VM

## Status

Accepted 2026-12-18, not yet implemented. Once the rollout starts it will be reflected in `docker/core/authentik/`, the `core` entry in `homelab-provisioning`'s Terraform `docker_vms` and Ansible `docker-hosts.yml` inventory, and the `authentik` router in `docker/edge/traefik/external-services.yaml`.

## Context

No app in the homelab uses single sign-on. Authelia on the edge VM does forward-auth only: its configuration has no `identity_providers` section, and several apps bypass it on the internal network (Vikunja, Immich, Paperless, Jellyfin, AFFiNE, n8n), so each keeps its own local user database. Grafana uses only a local admin login.

Most of these apps support OIDC natively. An OIDC provider would give them one user store, one place to manage MFA, and group-based roles, without putting every request through forward-auth.

Authelia was picked for the edge because, at the time, no 24/7 host had free RAM. Authentik ran only in the k3s cluster, which is powered off overnight, so logins would have failed whenever the cluster was down. Removing the Proxmox Datacenter Manager / Proxmox Backup Server VM on the 24/7 host frees 4 GB, which removes that constraint.

## Decision

**Authentik**, deployed with Docker Compose by doco-cd on a new **`core` VM** (4 GB, internal LAN subnet, on the 24/7 Proxmox host), with these choices:

- **Not on the edge VM.** The edge sits in the DMZ and is small (1.5 GB). Authentik has a large codebase and its own Postgres; neither belongs on the host that faces the internet. The edge only proxies `authentik.<domain>` to `core`, through one firewall rule from the DMZ to the LAN on Authentik's HTTP port.
- **Not on the observability VM.** Logins should not depend on the monitoring host, and monitoring should not share a failure domain with the thing it would alert about.
- **The PDM/PBS VM is removed** to free the RAM. PBS moves to the NAS later, as a separate change.
- **Configuration as Authentik blueprints** in `docker/core/authentik/blueprints/`, mounted read-only and applied by the worker. Providers, applications and groups live in Git. Client secrets and the Authentik secret key come from OpenBao through doco-cd's `external_secrets`; none are stored in blueprints, which do not export secrets.
- **`core` reuses the existing `doco-cd.txt` age key.** Secrets come from OpenBao, so it does not need its own SOPS key.
- **Backups at two levels.** A whole-VM backup of `core`, plus a nightly `pg_dump` of Authentik's Postgres to the NAS. The dump restores Authentik on its own, without rolling back the rest of the VM.
- **Grafana first.** It is Docker-hosted, supports generic OAuth natively, and keeps its local admin login as a fallback.
- **Forward-auth stays with Authelia for now.** Replacing it with an Authentik proxy outpost on the edge is a later, separate change.

## Alternatives Considered

**Authelia's built-in OIDC provider**
Rejected for now. It is still open beta: Beta 7 in 4.39 (the deployed version), with breaking changes planned for 4.40 and general availability not started as of 2026-12-17. It would also keep the identity provider on the DMZ host.

**Pocket ID** (the earlier roadmap recommendation)
Rejected. It is light and passkey-only, but it is a separate user store with no LDAP or proxy provider, so apps without OIDC would still need Authelia indefinitely.

**Authentik in the k3s cluster**
Rejected. The cluster is powered off on a schedule, and logins to Docker-hosted and Proxmox services must keep working while it is off.

**Authentik on the edge VM**
Rejected. The edge VM is too small, and an identity provider with its own database does not belong in the DMZ.

**Authentik on the observability VM**
Rejected. Logins would depend on the monitoring host, and observability has only about 1.3 GB free.

## Why this combination won

- **A full identity provider on a host that is always on**, outside the DMZ, with nothing internet-facing on it but one proxied hostname.
- **One user store for OIDC, LDAP and (later) proxy auth**, so apps without OIDC are covered without a second system.
- **It fits the existing model.** Compose stacks deployed by doco-cd, secrets in OpenBao, routing through the edge Traefik. The only new infrastructure is the VM and the stack.

## Consequences

- **`core` becomes a dependency for logins.** When it is down, existing app sessions keep working but new OIDC logins fail. Every app that moves to OIDC must keep, or document, a local break-glass admin login.
- **Postgres has to be backed up and restore-tested.** Losing it loses every user, group and client.
- **Memory use at homelab scale is not yet known.** Authentik's documented minimum is 2 cores and 2 GB. Memory limits start at about 1 GB for the server, 1 GB for the worker and 512 MB for Postgres, and get adjusted after measuring real use, before any app other than Grafana is added.
- **Two auth systems run side by side** until the proxy outpost replaces Authelia's forward-auth.

## Revisit if

- Authentik's real memory use does not fit in `core` alongside its other stacks.
- Authelia's OIDC provider reaches general availability and the proxy outpost turns out not to be needed. A single small binary on the edge could then cover both roles.
- The cluster stops being powered off on a schedule, which would make an in-cluster deployment viable again.
