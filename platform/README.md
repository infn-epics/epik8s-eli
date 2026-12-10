# ELI: Keycloak, LibreChat, ARGUS MCP and the ARGUS Knowledge Hub

The ELI-NP cluster (`kubectl --kubeconfig ~/kubeconfigs/kubeeli/config2`, over the ELI VPN) runs:

| What | Where | Address | Deployed by |
|---|---|---|---|
| Internal CA | ClusterIssuer `eli-internal-ca`, key in `cert-manager/eli-internal-ca` | | `argocd/epik8s-platform-auth.yaml` |
| Keycloak, realm `epik8s` | namespace `keycloak` | `https://keycloak.srv.int.eli-np.ro` | `argocd/epik8s-platform-auth.yaml` |
| LibreChat | namespace `ai-platform`, app `epik8s-platform-librechat` | `https://argus.srv.int.eli-np.ro` | `argocd/epik8s-platform-ai-platform.yaml` |
| ARGUS MCP for ELI | namespace `ai-platform`, app `epik8s-platform-eli-argus` | `eli-argus-argus-mcp.ai-platform:8000/sse` | `argocd/epik8s-platform-ai-platform.yaml` |
| ARGUS Knowledge Hub | namespace `argus-hub`, app `argus-hub` | `https://argus-hub.srv.int.eli-np.ro` | `argocd/argus-hub.yaml` |

Two generic charts, with ELI's values kept here: [epik8s-platform](https://github.com/infn-epics/epik8s-platform)
with `values.yaml` (the first four), and the [ARGUS Knowledge Hub](https://github.com/infn-argus/argus-knowledge-hub)
chart with `argus-hub/values.yaml`. Each Application in `argocd/` takes its chart from that chart's repository and
its values from this one, so nothing ELI-specific lives in a chart's repository. The hub's values set no image tag:
the chart's defaults are its latest release, so each release rolls out here by itself. The cluster as it was before,
and how it differs from k8sda: `live-2026-12-10/README.md`.

## Choices

- **No INFN AAI.** One Keycloak for everything, with local accounts made by an administrator. Two clients:
  `argus-librechat` (confidential, its secret in `keycloak/keycloak-realm-import` and in LibreChat's credentials)
  and `argus-knowledge-hub` (public, PKCE). The hub accepts both clients' tokens, so LibreChat calls the hub's MCP
  as the signed-in person.
- **An internal CA.** `*.srv.int.eli-np.ro` is internal: no public certificate can be issued, and HAProxy's default
  is its fake one. cert-manager issues each ingress a certificate from `eli-internal-ca`. Users import the CA once.
  LibreChat trusts it through `NODE_EXTRA_CA_CERTS` (the `ca.crt` in its own certificate Secret); the hub's API reads
  Keycloak's keys over plain HTTP inside the cluster, so it needs no CA.
- **LLMs from INFN's AI gateways** (`.90`, `.68`), reached directly: ELI has no GPU, and its pods need no proxy.
- **LibreChat's conversations in ELI's backend MongoDB** (`mongodb.backend`, database `LibreChat`), outside
  LibreChat's Application. That MongoDB has no authentication, as on k8sda.
- **ARGUS for ELI reads the deploy YAML** (`github.com/infn-epics/epik8s-eli`, `main`) and the `eli` namespace's
  live services. Writes are confirmed in two steps and are not done as the person (ELI's Olog takes no Keycloak
  tokens). Scaling IOCs and cleaning leftovers (`rbac.iocControl`, `leftoverCleanup`) are off.

## Installing, once

All from a machine on the ELI VPN, with `K="kubectl --kubeconfig $HOME/kubeconfigs/kubeeli/config2"`.

1. **Merge** the changes in epik8s-platform (the chart options), argus-knowledge-hub (default tags follow
   releases) and this repository to `main`: the Applications follow `main`.
2. **Secrets.** `bash platform/setup-secrets.sh`. It makes the namespaces `keycloak`, `ai-platform`,
   `argus-hub` and their Secrets, generates every password, and asks for the INFN AI gateway keys. Nothing is printed;
   a Secret that exists is left alone.
3. **Auth domain:** `$K apply -f platform/argocd/epik8s-platform-auth.yaml`. Wait for
   `$K -n keycloak get pods,certificate` (Keycloak builds at first start: a few minutes).
4. **The CA for your browser:**
   `$K -n cert-manager get secret eli-internal-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > eli-internal-ca.crt`,
   then import it (macOS: Keychain Access, System, "Always Trust"; Firefox: its own certificate store).
   Hand the same file to every user.
5. **Users.** `https://keycloak.srv.int.eli-np.ro/admin`, user `admin`, password
   `$K -n keycloak get secret keycloak-admin -o jsonpath='{.data.password}' | base64 -d`. In realm `epik8s`,
   *Users → Add user*: username, **email** (the hub knows people by it), *Email verified* on, group `eli`;
   then *Credentials → Set password*, temporary. The hub's first administrator is the address in
   `ARGUS_BOOTSTRAP_ADMINS` (`argus-hub/values.yaml`): give that person that email.
6. **The Knowledge Hub:** `$K apply -f platform/argocd/argus-hub.yaml`.
7. **LibreChat and ARGUS:** `$K apply -f platform/argocd/epik8s-platform-ai-platform.yaml`. It creates the
   Applications `epik8s-platform-librechat` and `epik8s-platform-eli-argus`.

## Checks

- `$K -n argocd get applications | grep -E 'epik8s-platform|argus-hub'`: all Synced and Healthy.
- `$K get certificate -A`: `keycloak-tls`, `argus-librechat-tls`, `argus-web-tls`, `argus-api-tls` Ready.
- `curl --cacert eli-internal-ca.crt https://keycloak.srv.int.eli-np.ro/realms/epik8s/.well-known/openid-configuration`
  answers, with `issuer` exactly `https://keycloak.srv.int.eli-np.ro/realms/epik8s`.
- `https://argus.srv.int.eli-np.ro` redirects to Keycloak and back; the tile "ARGUS ELI" lists PVs
  (ask it for "the IOCs of ELI and their state").
- `https://argus-hub.srv.int.eli-np.ro` signs in with the same account.

## The Knowledge Hub on ELI, compared with k8sda

- Sign-in is ELI's Keycloak: the API accepts the web's client and LibreChat's (`api.oidc.audience`), and reads
  Keycloak's keys inside the cluster over plain HTTP; the issuer it checks is Keycloak's public address. The hub
  knows people by their Keycloak e-mail.
- Longhorn volumes (replicated): the pods are not tied to a node, no `nodeSelector`.
- No public entry and no proxy; no mail relay yet (notifications stay in the app).
- Network policies off: LibreChat and ARGUS (namespace `ai-platform`) call `argus-api.argus-hub` inside the cluster.
- Metrics on: ELI's kube-prometheus-stack (release `prometheus`, namespace `argocd`) scrapes the API and PostgreSQL.
- `argus-secrets` holds new random values (`setup-secrets.sh`): no data moved from another installation.

## Later

- **A Knowledge Hub workspace for ELI**, then an ARGUS instance answering from it: an administrator token
  (`KNOWLEDGE_HUB_TOKEN` in `ai-platform/argus-mcp-instances-credentials`), and a `source: knowledgeHub` entry
  beside `eli-argus` in `values.yaml` (as `btf-argus-hub` in epik8s-platform's `values-k8sda.yaml`).
- **ELI's LDAP/AD** as a user federation in the realm, instead of local accounts.
- **A certificate from ELI's own CA**, if ELI IT has one: then users need no extra CA. Replace the ClusterIssuer.
- **Network policies** for `argus-hub` (off: LibreChat and ARGUS reach its API inside the cluster).
