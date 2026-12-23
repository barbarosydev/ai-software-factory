variable "namespace" {
  description = "Kubernetes namespace where the factory runs."
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.namespace)) > 0
    error_message = "namespace must not be empty."
  }
}

variable "image" {
  description = "Container image of the factory. The tag names the content (12 hex digits, set by scripts/factory-image.sh), or the image is pinned by digest."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9./-]+(:[0-9a-f]{12}|(:[a-zA-Z0-9._-]+)?@sha256:[0-9a-f]{64})$", var.image))
    error_message = "image must be repository:<12 hex digits of its content> or repository@sha256:<64 hex>."
  }
}

variable "litellm_url" {
  description = "Base URL of the LiteLLM API inside the cluster."
  type        = string
  nullable    = false

  validation {
    condition     = startswith(var.litellm_url, "http")
    error_message = "litellm_url must be an HTTP URL."
  }
}

variable "agent_key_secrets" {
  description = "Map of agent route name to the Secret with its LiteLLM key."
  type        = map(string)
  nullable    = false

  validation {
    condition     = length(setsubtract(["pm-agent", "dev-agent", "review-agent"], keys(var.agent_key_secrets))) == 0
    error_message = "agent_key_secrets needs the routes pm-agent, dev-agent and review-agent."
  }
}

variable "temporal_address" {
  description = "Host and port of the Temporal frontend inside the cluster."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9.-]+:[0-9]+$", var.temporal_address))
    error_message = "temporal_address must be host:port."
  }
}

variable "phoenix_url" {
  description = "Base URL of Arize Phoenix inside the cluster, for traces."
  type        = string
  nullable    = false

  validation {
    condition     = startswith(var.phoenix_url, "http")
    error_message = "phoenix_url must be an HTTP URL."
  }
}

variable "github_app_id" {
  description = "Id of the GitHub App the factory works as. Not secret."
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.github_app_id)) > 0
    error_message = "github_app_id must not be empty."
  }
}

variable "github_installation_id" {
  description = "Id of the installation of the GitHub App on the websites repo. Not secret."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9]+$", var.github_installation_id))
    error_message = "github_installation_id must be a number."
  }
}

variable "github_private_key" {
  description = "Private key of the GitHub App in PEM format. Write-only: it never reaches the Terraform state."
  type        = string
  ephemeral   = true
  sensitive   = true
  nullable    = false

  validation {
    condition     = startswith(var.github_private_key, "-----BEGIN")
    error_message = "github_private_key must be a key in PEM format."
  }
}

variable "secret_version" {
  description = "Increment after the private key of the GitHub App was replaced."
  type        = number
  default     = 1
  nullable    = false

  validation {
    condition     = var.secret_version >= 1 && floor(var.secret_version) == var.secret_version
    error_message = "secret_version must be a positive integer."
  }
}

variable "builds_storage" {
  description = "Size of the volume for the sites being built."
  type        = string
  default     = "1Gi"
  nullable    = false

  validation {
    condition     = can(regex("^[0-9]+(Mi|Gi)$", var.builds_storage))
    error_message = "builds_storage must be a size such as 1Gi."
  }
}
