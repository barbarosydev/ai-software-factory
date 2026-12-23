<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | = 1.17.2 |
| <a name="requirement_kubernetes"></a> [kubernetes](#requirement\_kubernetes) | ~> 3.5 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_kubernetes"></a> [kubernetes](#provider\_kubernetes) | ~> 3.5 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [kubernetes_deployment_v1.factory](https://registry.terraform.io/providers/hashicorp/kubernetes/latest/docs/resources/deployment_v1) | resource |
| [kubernetes_persistent_volume_claim_v1.builds](https://registry.terraform.io/providers/hashicorp/kubernetes/latest/docs/resources/persistent_volume_claim_v1) | resource |
| [kubernetes_secret_v1.github_app](https://registry.terraform.io/providers/hashicorp/kubernetes/latest/docs/resources/secret_v1) | resource |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_agent_key_secrets"></a> [agent\_key\_secrets](#input\_agent\_key\_secrets) | Map of agent route name to the Secret with its LiteLLM key. | `map(string)` | n/a | yes |
| <a name="input_builds_storage"></a> [builds\_storage](#input\_builds\_storage) | Size of the volume for the sites being built. | `string` | `"1Gi"` | no |
| <a name="input_github_app_id"></a> [github\_app\_id](#input\_github\_app\_id) | Id of the GitHub App the factory works as. Not secret. | `string` | n/a | yes |
| <a name="input_github_installation_id"></a> [github\_installation\_id](#input\_github\_installation\_id) | Id of the installation of the GitHub App on the websites repo. Not secret. | `string` | n/a | yes |
| <a name="input_github_private_key"></a> [github\_private\_key](#input\_github\_private\_key) | Private key of the GitHub App in PEM format. Write-only: it never reaches the Terraform state. | `string` | n/a | yes |
| <a name="input_image"></a> [image](#input\_image) | Container image of the factory. The tag names the content (12 hex digits, set by scripts/factory-image.sh), or the image is pinned by digest. | `string` | n/a | yes |
| <a name="input_litellm_url"></a> [litellm\_url](#input\_litellm\_url) | Base URL of the LiteLLM API inside the cluster. | `string` | n/a | yes |
| <a name="input_namespace"></a> [namespace](#input\_namespace) | Kubernetes namespace where the factory runs. | `string` | n/a | yes |
| <a name="input_phoenix_url"></a> [phoenix\_url](#input\_phoenix\_url) | Base URL of Arize Phoenix inside the cluster, for traces. | `string` | n/a | yes |
| <a name="input_secret_version"></a> [secret\_version](#input\_secret\_version) | Increment after the private key of the GitHub App was replaced. | `number` | `1` | no |
| <a name="input_temporal_address"></a> [temporal\_address](#input\_temporal\_address) | Host and port of the Temporal frontend inside the cluster. | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_deployment_name"></a> [deployment\_name](#output\_deployment\_name) | Name of the Deployment that runs the factory. |
| <a name="output_github_app_secret_name"></a> [github\_app\_secret\_name](#output\_github\_app\_secret\_name) | Name of the Secret with the private key of the GitHub App. |
<!-- END_TF_DOCS -->
