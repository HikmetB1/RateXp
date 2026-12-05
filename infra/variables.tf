variable "subscription_id" {
  description = "Azure subscription to deploy into."
  type        = string
}

variable "project" {
  description = "Short name used to prefix every resource."
  type        = string
  default     = "ratexp"
}

variable "environment" {
  description = "Environment name. Empty = the default (prod) deployment, named after the project alone (ratexp-app). A non-empty value (e.g. \"dev\") goes into every name (ratexp-dev-app). core marks its Dynatrace and Bluebox records with the environment, prod for the default."
  type        = string
  default     = ""
}

variable "location" {
  description = "Azure region for all resources."
  type        = string
  default     = "westeurope"
}

variable "plan_sku" {
  description = "App Service Plan SKU shared by core, app and the Functions (retention, and the seeder when enable_seeder). B1 is the cheapest that runs custom containers; production runs all four on B2."
  type        = string
  default     = "B1"
}

variable "image_tag" {
  description = "Tag of the core/app images in ACR that the web apps run."
  type        = string
  default     = "latest"
}

variable "pg_database" {
  description = "Database name created on the server."
  type        = string
  default     = "ratexp"
}

variable "shared_postgres_server_name" {
  description = "Name of an existing PostgreSQL Flexible Server to create pg_database on (non-default environments). Empty creates a new server."
  type        = string
  default     = ""
}

variable "shared_postgres_resource_group" {
  description = "Resource group of the existing server named in shared_postgres_server_name."
  type        = string
  default     = ""
}

variable "pg_sku_name" {
  description = "PostgreSQL Flexible Server SKU. Burstable B1ms is the cheapest."
  type        = string
  default     = "B_Standard_B1ms"
}

variable "pg_storage_mb" {
  description = "PostgreSQL storage in MB (smallest tier)."
  type        = number
  default     = 32768
}

variable "pg_version" {
  description = "PostgreSQL major version."
  type        = string
  default     = "16"
}

variable "entra_admin_object_id" {
  description = "Entra object id to set as PostgreSQL admin. Defaults to the deployer."
  type        = string
  default     = ""
}

variable "entra_admin_principal_name" {
  description = "Display name of the PostgreSQL Entra admin (user/SP/group name)."
  type        = string
  default     = "ratexp-deployer"
}

variable "entra_admin_principal_type" {
  description = "Type of the Entra admin principal: User, ServicePrincipal, or Group."
  type        = string
  default     = "User"
}

variable "enable_seeder" {
  description = "Provision the seeder Azure Function plus its Azure OpenAI (AI Foundry) account. The timer-triggered agent seeds demo feedback into core and costs model credits. Off by default."
  type        = bool
  default     = false
}

variable "seed_schedule" {
  description = "NCRONTAB cadence (with seconds) for the seeder's two timer triggers, one skill run and one session run per tick. Default fires once a minute (each run is a multi-call agent; faster overlaps runs and hits the model's rate limit)."
  type        = string
  default     = "0 * * * * *"
}

variable "seeder_model" {
  description = "LangChain init_chat_model id the seeder uses. azure_openai:<deployment> auths to the AI Foundry account via Managed Identity (passwordless)."
  type        = string
  default     = "azure_openai:gpt-4o-mini"
}

variable "aoai_sku_name" {
  description = "Azure OpenAI account SKU. S0 is the standard pay-as-you-go tier."
  type        = string
  default     = "S0"
}

variable "aoai_deployment" {
  description = "Name of the chat model deployment the seeder targets (must match the deployment in seeder_model)."
  type        = string
  default     = "gpt-4o-mini"
}

variable "aoai_model" {
  description = "Azure OpenAI base model to deploy."
  type        = string
  default     = "gpt-4o-mini"
}

variable "aoai_model_version" {
  description = "Version of the Azure OpenAI base model to deploy."
  type        = string
  default     = "2024-07-18"
}

variable "aoai_deployment_sku" {
  description = "Deployment SKU for the seeder's and the labeling model. gpt-4o-mini and gpt-5-nano in many regions (e.g. westeurope) are only offered as GlobalStandard, not regional Standard."
  type        = string
  default     = "GlobalStandard"
}

variable "aoai_capacity" {
  description = "Deployment capacity in thousands of tokens per minute (TPM). Drawn from the subscription's regional quota. 100 leaves room for the seeder's skill and session runs firing together; GlobalStandard bills per token used, not per capacity."
  type        = number
  default     = 100
}

variable "openai_api_version" {
  description = "Azure OpenAI REST API version the seeder's client uses (OPENAI_API_VERSION app setting)."
  type        = string
  default     = "2024-10-21"
}

variable "enable_labeling" {
  description = "Have core label each rating and each consented trajectory, one value per label group of core/config.yaml labeling.groups, with a cheap model on the Azure OpenAI (AI Foundry) account, which this also provisions. The same model reads each reply to an SDK rating question. Costs model credits per rating with a comment, per trajectory and per SDK reply. Off by default."
  type        = bool
  default     = false
}

variable "labeling_model" {
  description = "Azure OpenAI base model core labels with, deployed under the same name. Must match model.deployment in core/config.yaml."
  type        = string
  default     = "gpt-5-nano"
}

variable "labeling_model_version" {
  description = "Version of the labeling model to deploy."
  type        = string
  default     = "2025-08-07"
}

variable "labeling_capacity" {
  description = "Labeling deployment capacity in thousands of tokens per minute (TPM). One label reads about 5k tokens, so 50 leaves room for bursts; GlobalStandard bills per token used, not per capacity."
  type        = number
  default     = 50
}

variable "enable_redaction" {
  description = "Provision the Azure AI Language account + core's access to it, so the azure redaction adapter is always ready to flip to (an idle account bills nothing - it's per-request). Off by default."
  type        = bool
  default     = false
}

variable "redaction_provider" {
  description = "Which redaction adapter core actively uses, set on core as RATEXP_REDACTION_PROVIDER. \"presidio\" runs in-process (no per-call cost); \"azure\" uses the Language account (billed per text record). The Language account is provisioned whenever enable_redaction, so flipping to azure is just changing this + restarting core - no rebuild or re-provision."
  type        = string
  default     = "presidio"
  validation {
    condition     = contains(["presidio", "azure"], var.redaction_provider)
    error_message = "redaction_provider must be \"presidio\" or \"azure\"."
  }
}

variable "language_sku_name" {
  description = "Azure AI Language (Cognitive Services) SKU. F0 is the free tier (one per subscription); S is pay-as-you-go."
  type        = string
  default     = "F0"
}

# Non-default environments (e.g. dev) reuse an existing Language account instead of
# creating their own - the free F0 tier is one-per-subscription and already used by
# prod. These point core's redaction at that shared account; leave empty for prod.
variable "shared_language_account_name" {
  description = "Name of an existing Azure AI Language account to reuse for redaction (non-default environments). Empty creates a new account."
  type        = string
  default     = ""
}

variable "shared_language_resource_group" {
  description = "Resource group of the existing Language account named in shared_language_account_name."
  type        = string
  default     = ""
}

# Dynatrace destination adapter (see core/modules/write/adapters/write_to_dynatrace.py). Whether the
# app_be_dynatrace adapter runs is in core/config.yaml; its tenant URL and token are
# per-environment, set on core as the DT_TENANT_URL / DT_ACCESS_TOKEN app settings.
# Empty = the adapter is enabled in config.yaml but inert (no tenant/token), which is fine.
variable "dynatrace_tenant_url" {
  description = "Dynatrace environment (tenant) base URL for the app_be_dynatrace adapter, e.g. https://xxxx.live.dynatrace.com. Sets DT_TENANT_URL on core."
  type        = string
  default     = ""
}

variable "dynatrace_access_token" {
  description = "Dynatrace token for the app_be_dynatrace adapter's OTLP ingest. Secret - pass via TF_VAR_dynatrace_access_token or a gitignored *.tfvars, never commit it. Sets DT_ACCESS_TOKEN on core (and on app when the dashboard reads from Dynatrace)."
  type        = string
  default     = ""
  sensitive   = true
}

# Phoenix destination adapter (see core/modules/write/adapters/write_to_phoenix.py). Whether it
# runs is in core/config.yaml; empty values leave it enabled but inert, like Dynatrace above.
variable "phoenix_collector_endpoint" {
  description = "Arize Phoenix space URL, e.g. https://app.phoenix.arize.com/s/your-space. Sets PHOENIX_COLLECTOR_ENDPOINT on core."
  type        = string
  default     = ""
}

variable "phoenix_api_key" {
  description = "Arize Phoenix API key. Secret - pass via TF_VAR_phoenix_api_key or a gitignored *.tfvars, never commit it. Sets PHOENIX_API_KEY on core."
  type        = string
  default     = ""
  sensitive   = true
}

variable "phoenix_project_name" {
  description = "Phoenix project core writes into. Sets PHOENIX_PROJECT_NAME on core."
  type        = string
  default     = ""
}

# Bluebox destination adapter (see core/modules/write/adapters/write_to_bluebox.py). Whether it
# runs is in core/config.yaml; empty values leave it enabled but inert, like Dynatrace above.
variable "bluebox_otlp_endpoint" {
  description = "Bluebox workspace OTLP endpoint, as `bluebox otlp-endpoint` prints it. Sets BLUEBOX_OTLP_ENDPOINT on core."
  type        = string
  default     = ""
}

variable "bluebox_otlp_token" {
  description = "Bluebox ingest token. Secret - pass via TF_VAR_bluebox_otlp_token or a gitignored *.tfvars, never commit it. Sets BLUEBOX_OTLP_TOKEN on core."
  type        = string
  default     = ""
  sensitive   = true
}

variable "dynatrace_query_url" {
  description = "Dynatrace DQL/apps host (e.g. https://xxxx.apps.dynatrace.com) the dashboard queries when the dynatrace read source is enabled. Sets DT_QUERY_URL on app."
  type        = string
  default     = ""
}
