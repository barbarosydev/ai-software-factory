# infra/terraform/environments/local

Local k3d environment: pinned providers (`kubernetes ~> 3.5`, `helm ~> 3.3`, `random ~> 3.8`), the `ai-platform` namespace, and the module calls for the local stack. State stays here, local and gitignored.

## Usage

```bash
task plan
task apply
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | = 1.17.2 |
| <a name="requirement_helm"></a> [helm](#requirement\_helm) | ~> 3.3 |
| <a name="requirement_kubernetes"></a> [kubernetes](#requirement\_kubernetes) | ~> 3.5 |
| <a name="requirement_random"></a> [random](#requirement\_random) | ~> 3.8 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_platform"></a> [platform](#module\_platform) | ../../modules/platform | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_factory"></a> [factory](#input\_factory) | Image of the factory and the ids of its GitHub App. Set by scripts/terraform.sh. Null installs the platform without the factory. | <pre>object({<br/>    image                  = string<br/>    github_app_id          = string<br/>    github_installation_id = string<br/>  })</pre> | `null` | no |
| <a name="input_factory_github_private_key"></a> [factory\_github\_private\_key](#input\_factory\_github\_private\_key) | Private key of the GitHub App in PEM format, needed with factory. Write-only: it never reaches the Terraform state. | `string` | `""` | no |
| <a name="input_kube_context"></a> [kube\_context](#input\_kube\_context) | Kubeconfig context name for the local k3d cluster. | `string` | `"k3d-ai-software-factory"` | no |
| <a name="input_kubeconfig_path"></a> [kubeconfig\_path](#input\_kubeconfig\_path) | Absolute path of the project kubeconfig (a checkout's .kube/config). Empty uses this checkout's own. Set by scripts/terraform.sh so git worktrees share one cluster. | `string` | `""` | no |
| <a name="input_litellm_store_prompts"></a> [litellm\_store\_prompts](#input\_litellm\_store\_prompts) | Whether LiteLLM stores request/response prompt payloads in spend logs for the Admin UI (false = metadata-only by default). | `bool` | `false` | no |
| <a name="input_model_routes"></a> [model\_routes](#input\_model\_routes) | Map of agent route name to Ollama model tag. | `map(string)` | <pre>{<br/>  "dev-agent": "gemma4:e4b",<br/>  "pm-agent": "gemma4:12b",<br/>  "review-agent": "gemma4:12b"<br/>}</pre> | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_litellm_agent_key_secrets"></a> [litellm\_agent\_key\_secrets](#output\_litellm\_agent\_key\_secrets) | Map of agent route name to the Kubernetes Secret holding its virtual key. |
| <a name="output_litellm_url"></a> [litellm\_url](#output\_litellm\_url) | Local HTTP URL for LiteLLM via Traefik. |
| <a name="output_phoenix_otlp_http_traces_endpoint"></a> [phoenix\_otlp\_http\_traces\_endpoint](#output\_phoenix\_otlp\_http\_traces\_endpoint) | Full host OTLP HTTP/protobuf traces ingestion endpoint for Arize Phoenix. |
| <a name="output_phoenix_url"></a> [phoenix\_url](#output\_phoenix\_url) | Local HTTP URL for the Arize Phoenix UI via Traefik. |
| <a name="output_temporal_grpc_endpoint"></a> [temporal\_grpc\_endpoint](#output\_temporal\_grpc\_endpoint) | Host gRPC endpoint for the Temporal CLI and SDK workers on the Mac. |
| <a name="output_temporal_web_url"></a> [temporal\_web\_url](#output\_temporal\_web\_url) | Local HTTP URL for the Temporal Web UI via Traefik. |
<!-- END_TF_DOCS -->