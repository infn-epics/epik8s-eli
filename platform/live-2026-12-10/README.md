# ELI cluster, live state on 2026-12-10

Read-only dump of the ELI cluster (`kubectl --kubeconfig ~/kubeconfigs/kubeeli/config2`, over the
ELI VPN), taken before installing the ai-platform and Keycloak there. No Secret contents are in
these files: Argo CD's repository Secrets are listed by name only.

## How ELI differs from k8sda

| | k8sda | ELI |
|---|---|---|
| Kubernetes | RKE2 1.33 | kubeadm-style 1.30.13, containerd, 3 control-plane + 3 workers |
| CNI | Canal + Multus/whereabouts | Calico (tigera-operator), no Multus |
| Ingress | `nginx` (rke2-ingress-nginx), GEANT wildcard as default cert | `haproxy` (jcmoraisjr/haproxy-ingress v0.14.6), LB 10.16.4.200, **default cert is the controller's fake one** |
| DNS | `*.k8sda.lnf.infn.it` | wildcard `*.srv.int.eli-np.ro` → 10.16.4.200, internal only |
| TLS | cert-manager + GEANT wildcard | cert-manager v1.19.1 installed, **no ClusterIssuer**; every ingress is plain HTTP (`docs-tls`, `kibana-tls`, `kubernetes-dashboard-certs` are referenced but do not exist) |
| Storage | `local-path(-retain)`, `nfs20t`, `archiver-*`, `cephfs-rwx` | `longhorn` (default, reclaim Delete), `ssrip-sc01` (NFS subdir, Delete) |
| GPUs | yes (vllm) | **none** |
| Egress | through `squid.lnf.infn.it:3128` | direct: GitHub, GHCR, INFN AAI, INFN AI gateways reachable from pods; LNF-internal hosts (Marconi, baltig) not |
| Argo CD | 2.x/3.x | v3.2.0 (helm release `argocd`), project `default` only, `url` still `argocd.example.com` |
| Monitoring | kube-prometheus-stack in `monitoring` | kube-prometheus-stack in `argocd` namespace (release `prometheus`), no metrics-server |
| Backend | `backend`: MongoDB, ECK, Strimzi | `backend`: MongoDB (no auth), ECK Elasticsearch + Kibana, Strimzi Kafka |
| MetalLB pool | VLAN 108 pools | `first-pool` 10.16.4.200-220 (200 haproxy, 202/203 gateways, 204-207 Kafka) |
| Not present | | `ai-platform`, `keycloak`, `logging`, any `argus*` namespace |

## Files

`nodes.txt`, `namespaces.txt`, `storageclasses.yaml`, `ingressclasses.yaml`, `ingresses.txt`,
`loadbalancer-services.txt`, `metallb.yaml`, `haproxy-ingress.yaml`, `cert-manager.txt`,
`argocd-applications.txt`, `argocd-appprojects.yaml`, `argocd-config.yaml`,
`argocd-repo-secrets-names.txt`, `helm-releases.txt`, `crds.txt`, `pvcs.txt`, `pvs.txt`,
`backend.txt`, `networkpolicies.txt`, `resourcequotas.txt`, `version.yaml`.
