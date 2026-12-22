output "litellm_url" {
  description = "Local HTTP URL for LiteLLM via Traefik."
  value       = module.platform.litellm_url
}

output "litellm_agent_key_secrets" {
  description = "Map of agent route name to the Kubernetes Secret holding its virtual key."
  value       = module.platform.litellm_agent_key_secrets
}

output "temporal_web_url" {
  description = "Local HTTP URL for the Temporal Web UI via Traefik."
  value       = module.platform.temporal_web_url
}

output "temporal_grpc_endpoint" {
  description = "Host gRPC endpoint for the Temporal CLI and SDK workers on the Mac."
  value       = module.platform.temporal_grpc_endpoint
}

output "phoenix_url" {
  description = "Local HTTP URL for the Arize Phoenix UI via Traefik."
  value       = module.platform.phoenix_url
}

output "phoenix_otlp_http_traces_endpoint" {
  description = "Full host OTLP HTTP/protobuf traces ingestion endpoint for Arize Phoenix."
  value       = module.platform.phoenix_otlp_http_traces_endpoint
}
