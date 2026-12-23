# The k3d cluster on the Mac. Everything it shares with other environments is in the platform module.
module "platform" {
  source = "../../modules/platform"

  model_host            = "host.k3d.internal"
  model_routes          = var.model_routes
  litellm_store_prompts = var.litellm_store_prompts

  factory                    = var.factory
  factory_github_private_key = var.factory_github_private_key
}
