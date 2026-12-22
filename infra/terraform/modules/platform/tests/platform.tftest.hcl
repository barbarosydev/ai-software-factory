# Proves the platform module, offline with mocked providers:
# - an environment only has to say where the models run and which routes exist;
# - each service reads the database login made for it, and LiteLLM the model Service;
# - image tags that do not match their chart or server version are rejected.

mock_provider "kubernetes" {}
mock_provider "helm" {}
mock_provider "random" {}

variables {
  model_host = "models.example.internal"
  model_routes = {
    "pm-agent" = "gemma4:12b"
  }
}

run "services_are_wired_together" {
  command = plan

  assert {
    condition     = output.namespace == "ai-platform"
    error_message = "The platform must default to the ai-platform namespace."
  }

  assert {
    condition     = toset(keys(output.postgres_user_secrets)) == toset(["litellm", "temporal", "phoenix"])
    error_message = "Every service needs its own database login."
  }

  assert {
    condition     = toset(keys(output.litellm_agent_key_secrets)) == toset(["pm-agent"])
    error_message = "Every route needs its own LiteLLM key."
  }

  assert {
    condition     = output.ollama_service == "ollama" && output.temporal_frontend_service == "temporal-frontend"
    error_message = "Service names that other parts rely on must not change."
  }
}

run "empty_model_settings_are_rejected" {
  command = plan

  variables {
    model_host   = ""
    model_routes = {}
  }

  expect_failures = [var.model_host, var.model_routes]
}

run "litellm_image_that_differs_from_its_chart_is_rejected" {
  command = plan

  variables {
    litellm_image_tag = "1.0.0@sha256:0000000000000000000000000000000000000000000000000000000000000000"
  }

  expect_failures = [var.litellm_image_tag]
}

run "temporal_admin_tools_that_differ_from_the_server_are_rejected" {
  command = plan

  variables {
    temporal_admin_tools_image_tag = "1.0.0@sha256:0000000000000000000000000000000000000000000000000000000000000000"
  }

  expect_failures = [var.temporal_admin_tools_image_tag]
}
