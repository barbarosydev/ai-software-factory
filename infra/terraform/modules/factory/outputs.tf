output "deployment_name" {
  description = "Name of the Deployment that runs the factory."
  value       = kubernetes_deployment_v1.factory.metadata[0].name
}

output "github_app_secret_name" {
  description = "Name of the Secret with the private key of the GitHub App."
  value       = kubernetes_secret_v1.github_app.metadata[0].name
}
