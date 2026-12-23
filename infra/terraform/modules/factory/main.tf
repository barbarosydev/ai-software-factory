# The factory itself: one pod that works on the GitHub issues and runs the agents.

locals {
  name = "factory"
  common_labels = {
    "app.kubernetes.io/name"       = local.name
    "app.kubernetes.io/part-of"    = "ai-software-factory"
    "app.kubernetes.io/component"  = "worker"
    "app.kubernetes.io/managed-by" = "terraform"
  }
  selector_labels = {
    "app.kubernetes.io/name"      = local.name
    "app.kubernetes.io/component" = "worker"
  }

  settings = {
    FACTORY_LITELLM_URL            = var.litellm_url
    FACTORY_TEMPORAL_ADDRESS       = var.temporal_address
    FACTORY_PHOENIX_URL            = var.phoenix_url
    FACTORY_GITHUB_APP_ID          = var.github_app_id
    FACTORY_GITHUB_INSTALLATION_ID = var.github_installation_id
  }
  # Environment variable => the Secret and the key in it.
  secret_settings = merge(
    { for route, secret in var.agent_key_secrets :
      "FACTORY_${upper(replace(route, "-", "_"))}_KEY" => { name = secret, key = "api_key" }
    },
    { FACTORY_GITHUB_PRIVATE_KEY = {
      name = kubernetes_secret_v1.github_app.metadata[0].name, key = "private_key"
    } },
  )
}

resource "kubernetes_secret_v1" "github_app" {
  metadata {
    name      = "${local.name}-github-app"
    namespace = var.namespace
    labels    = local.common_labels
  }

  type = "Opaque"

  data_wo = {
    private_key = var.github_private_key
  }

  data_wo_revision = var.secret_version
}

# A build has several steps, and a later one reads the files of an earlier one. The volume
# keeps them when the pod is replaced in between.
resource "kubernetes_persistent_volume_claim_v1" "builds" {
  metadata {
    name      = "${local.name}-builds"
    namespace = var.namespace
    labels    = local.common_labels
  }

  spec {
    access_modes = ["ReadWriteOnce"]
    resources {
      requests = {
        storage = var.builds_storage
      }
    }
  }

  wait_until_bound = false # it is bound when the first pod uses it
}

resource "kubernetes_deployment_v1" "factory" {
  metadata {
    name      = local.name
    namespace = var.namespace
    labels    = local.common_labels
  }

  lifecycle {
    ignore_changes = [
      # Set by `kubectl rollout restart`, after the LiteLLM keys were rotated.
      spec[0].template[0].metadata[0].annotations["kubectl.kubernetes.io/restartedAt"],
    ]
  }

  wait_for_rollout = false # the pod restarts until Temporal answers; scripts/terraform.sh waits for it

  spec {
    replicas = 1 # the models handle one request at a time, so a second pod would only wait

    strategy {
      type = "Recreate"
    }

    selector {
      match_labels = local.selector_labels
    }

    template {
      metadata {
        labels = local.common_labels
        annotations = {
          "ai-software-factory/secret_version" = tostring(var.secret_version) # a new key restarts the pod
        }
      }

      spec {
        automount_service_account_token  = false
        enable_service_links             = false
        share_process_namespace          = true # cleans up after browsers that outlive a check
        termination_grace_period_seconds = 30

        security_context {
          run_as_non_root = true
          run_as_user     = 1001
          run_as_group    = 1001
          fs_group        = 1001
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }

        container {
          name              = local.name
          image             = var.image
          image_pull_policy = "IfNotPresent"

          dynamic "env" {
            for_each = local.settings
            content {
              name  = env.key
              value = env.value
            }
          }

          dynamic "env" {
            for_each = local.secret_settings
            content {
              name = env.key
              value_from {
                secret_key_ref {
                  name = env.value.name
                  key  = env.value.key
                }
              }
            }
          }

          resources {
            requests = {
              cpu    = "100m"
              memory = "512Mi"
            }
            limits = {
              cpu    = "2000m"
              memory = "2Gi"
            }
          }

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }

          volume_mount {
            name       = "builds"
            mount_path = "/builds"
          }

          volume_mount {
            name       = "tmp"
            mount_path = "/tmp"
          }
        }

        volume {
          name = "builds"
          persistent_volume_claim {
            claim_name = kubernetes_persistent_volume_claim_v1.builds.metadata[0].name
          }
        }

        volume {
          name = "tmp"
          empty_dir {}
        }
      }
    }
  }
}
