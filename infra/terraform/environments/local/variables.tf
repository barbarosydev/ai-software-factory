variable "kube_context" {
  description = "Kubeconfig context name for the local k3d cluster."
  type        = string
  default     = "k3d-ai-software-factory"
  nullable    = false

  validation {
    condition     = var.kube_context == "k3d-ai-software-factory"
    error_message = "Only the k3d-ai-software-factory context is allowed for the local environment."
  }
}

variable "kubeconfig_path" {
  description = "Absolute path of the project kubeconfig (a checkout's .kube/config). Empty uses this checkout's own. Set by scripts/terraform.sh so git worktrees share one cluster."
  type        = string
  default     = ""
  nullable    = false

  validation {
    condition     = var.kubeconfig_path == "" || (startswith(var.kubeconfig_path, "/") && endswith(var.kubeconfig_path, "/.kube/config") && var.kubeconfig_path != pathexpand("~/.kube/config"))
    error_message = "kubeconfig_path must be empty or the absolute path of a checkout's .kube/config, never the global ~/.kube/config."
  }
}

variable "model_routes" {
  description = "Map of agent route name to Ollama model tag."
  type        = map(string)
  default = {
    "pm-agent"     = "gemma4:12b"
    "dev-agent"    = "gemma4:e4b"
    "review-agent" = "gemma4:12b"
  }
  nullable = false

  validation {
    condition     = length(var.model_routes) > 0 && alltrue([for k, v in var.model_routes : length(trimspace(k)) > 0 && length(trimspace(v)) > 0])
    error_message = "model_routes must contain at least one non-empty agent route and Ollama model tag."
  }
}

variable "litellm_store_prompts" {
  description = "Whether LiteLLM stores request/response prompt payloads in spend logs for the Admin UI (false = metadata-only by default)."
  type        = bool
  default     = false
  nullable    = false
}

variable "factory" {
  description = "Image of the factory and the ids of its GitHub App. Set by scripts/terraform.sh. Null installs the platform without the factory."
  type = object({
    image                  = string
    github_app_id          = string
    github_installation_id = string
  })
  default = null
}

variable "factory_github_private_key" {
  description = "Private key of the GitHub App in PEM format, needed with factory. Write-only: it never reaches the Terraform state."
  type        = string
  default     = ""
  ephemeral   = true
  sensitive   = true
  nullable    = false
}
