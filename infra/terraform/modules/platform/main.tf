# The whole platform. Every environment calls this module and sets only what differs.

resource "kubernetes_namespace_v1" "ai_platform" {
  metadata {
    name = var.namespace
    labels = {
      "app.kubernetes.io/part-of"    = "ai-software-factory"
      "app.kubernetes.io/managed-by" = "terraform"
    }
  }
}

module "postgres" {
  source = "../postgres"

  namespace              = kubernetes_namespace_v1.ai_platform.metadata[0].name
  operator_chart_version = var.cnpg_operator_chart_version
  operator_image_tag     = var.cnpg_operator_image_tag
  cluster_chart_version  = var.cnpg_cluster_chart_version
  postgres_version       = var.postgres_version
  postgres_image_name    = var.postgres_image_name
}

module "model_backend" {
  source = "../model-backend"

  namespace    = kubernetes_namespace_v1.ai_platform.metadata[0].name
  host_address = var.model_host
}

module "litellm" {
  source = "../litellm"

  namespace                   = kubernetes_namespace_v1.ai_platform.metadata[0].name
  chart_version               = var.litellm_chart_version
  image_tag                   = var.litellm_image_tag
  db_endpoint                 = module.postgres.rw_service_name
  db_secret_name              = module.postgres.user_secret_names["litellm"]
  ollama_api_base             = module.model_backend.api_base
  model_routes                = var.model_routes
  store_prompts_in_spend_logs = var.litellm_store_prompts

  depends_on = [
    module.postgres,
    module.model_backend,
  ]
}

module "temporal" {
  source = "../temporal"

  namespace             = kubernetes_namespace_v1.ai_platform.metadata[0].name
  chart_version         = var.temporal_chart_version
  server_image_tag      = var.temporal_server_image_tag
  admin_tools_image_tag = var.temporal_admin_tools_image_tag
  ui_image_tag          = var.temporal_ui_image_tag
  db_endpoint           = module.postgres.rw_service_name
  db_secret_name        = module.postgres.user_secret_names["temporal"]

  depends_on = [
    module.postgres,
  ]
}

module "observability" {
  source = "../observability"

  namespace      = kubernetes_namespace_v1.ai_platform.metadata[0].name
  image_name     = var.phoenix_image_name
  db_endpoint    = module.postgres.rw_service_name
  db_secret_name = module.postgres.user_secret_names["phoenix"]
  retention_days = var.phoenix_retention_days

  depends_on = [
    module.postgres,
  ]
}

module "network_policies" {
  source = "../network-policies"

  namespace = kubernetes_namespace_v1.ai_platform.metadata[0].name

  depends_on = [
    module.postgres,
    module.litellm,
    module.temporal,
    module.observability,
  ]
}

module "factory" {
  source = "../factory"
  count  = var.factory == null ? 0 : 1

  namespace              = kubernetes_namespace_v1.ai_platform.metadata[0].name
  image                  = var.factory.image
  github_app_id          = var.factory.github_app_id
  github_installation_id = var.factory.github_installation_id
  github_private_key     = var.factory_github_private_key
  agent_key_secrets      = module.litellm.agent_key_secret_names
  litellm_url            = "http://litellm:4000/v1"
  temporal_address       = "${module.temporal.frontend_service_name}:7233"
  phoenix_url            = "http://${module.observability.service_name}:6006"

  depends_on = [
    module.network_policies,
  ]
}
