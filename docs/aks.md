# The path to AKS

Nothing here is built yet. This page lists what changes when the platform moves from k3d to Azure Kubernetes Service, so that local choices do not block it.

The plan is a second environment next to `infra/terraform/environments/local`. Both call `infra/terraform/modules/platform`, so the services and their versions stay the same. It needs two folders, `cluster/` and `platform/`, because the cluster has to exist before Terraform can install anything in it.

| Part | Local | AKS | Change needed |
| --- | --- | --- | --- |
| Cluster | k3d, created by a script | AKS, created by Terraform | New environment and a cluster module |
| Terraform state | Local file | Azure Storage with locking | Backend setting |
| PostgreSQL | CloudNativePG, one instance | CloudNativePG with replicas, or Azure Database for PostgreSQL | Module inputs, or a new module with the same outputs |
| Models | Ollama on the Mac | A GPU node pool or a cloud model | `model-backend` module and LiteLLM routes; agents stay the same |
| Secrets | Write-only Kubernetes Secrets | Azure Key Vault with workload identity | A new secrets module |
| Web access | Traefik on loopback, no login | Ingress with TLS and login | Required before anything is public |
| Temporal gRPC | Loopback port for the Mac | Inside the cluster only | Service type as a module input |
| Factory | A Deployment, image imported into k3d | The same Deployment | Image in a registry, pinned by digest; storage class for its volume |

## Rules that keep the path open

- Environment differences are inputs of the `platform` module. The model host already is one. Ingress class, host names, the Temporal service type and the Traefik selectors in the network policies are still fixed to the local cluster and become inputs in phase 5.
- The factory reads its addresses from environment variables. Its only state on disk is the volume with the builds.
- Cloud credentials never enter this repo or a coding assistant's conversation.
