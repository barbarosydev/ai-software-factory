# Proves the factory module, offline with a mocked Kubernetes provider:
# - the pod gets its keys from Secrets, and the private key stays out of the plan;
# - it runs without root, without extra rights and with a read-only file system;
# - image names that can change under the same name are rejected.

mock_provider "kubernetes" {}

variables {
  namespace = "ai-platform"
  image     = "ai-software-factory:0123456789ab"
  agent_key_secrets = {
    "pm-agent"     = "litellm-pm-agent-key"
    "dev-agent"    = "litellm-dev-agent-key"
    "review-agent" = "litellm-review-agent-key"
  }
  litellm_url            = "http://litellm:4000/v1"
  temporal_address       = "temporal-frontend:7233"
  phoenix_url            = "http://phoenix:6006"
  github_app_id          = "1"
  github_installation_id = "2"
  github_private_key     = "-----BEGIN TEST"
}

run "keys_come_from_secrets" {
  command = plan

  assert {
    condition = {
      for env in kubernetes_deployment_v1.factory.spec[0].template[0].spec[0].container[0].env :
      env.name => env.value_from[0].secret_key_ref[0].name if endswith(env.name, "_KEY")
      } == {
      FACTORY_PM_AGENT_KEY       = "litellm-pm-agent-key"
      FACTORY_DEV_AGENT_KEY      = "litellm-dev-agent-key"
      FACTORY_REVIEW_AGENT_KEY   = "litellm-review-agent-key"
      FACTORY_GITHUB_PRIVATE_KEY = "factory-github-app"
    }
    error_message = "Every key must come from its Secret."
  }

  assert {
    condition     = kubernetes_secret_v1.github_app.data_wo_revision == 1
    error_message = "The private key must be written with its version."
  }
}

run "the_pod_has_no_extra_rights" {
  command = plan

  assert {
    condition     = kubernetes_deployment_v1.factory.spec[0].template[0].spec[0].security_context[0].run_as_non_root
    error_message = "The factory must not run as root."
  }

  assert {
    condition     = kubernetes_deployment_v1.factory.spec[0].template[0].spec[0].container[0].security_context[0].read_only_root_filesystem
    error_message = "The file system of the image must be read-only."
  }

  assert {
    condition     = !kubernetes_deployment_v1.factory.spec[0].template[0].spec[0].automount_service_account_token
    error_message = "The factory must not get a token for the Kubernetes API."
  }
}

run "latest_is_rejected" {
  command = plan

  variables {
    image = "ai-software-factory:latest"
  }

  expect_failures = [var.image]
}

run "missing_settings_are_rejected" {
  command = plan

  variables {
    agent_key_secrets  = { "pm-agent" = "litellm-pm-agent-key" }
    github_private_key = ""
  }

  expect_failures = [var.agent_key_secrets, var.github_private_key]
}
