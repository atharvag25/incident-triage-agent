variable "project_name" {
  description = "Project identifier used for resource naming."
  type        = string
  default     = "incident-triage-agent"
}

variable "environment" {
  description = "Deployment environment."
  type        = string
  default     = "dev"
}

variable "location" {
  description = "Azure region for future resources."
  type        = string
}
