# Recursos da Alexandria no projeto hubstry-app. Nada aqui altera cotas, orçamentos ou recursos das outras frentes.
terraform {
  required_version = "~> 1.13.13"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
  backend "gcs" {
    bucket = "hubstry-app-alexandria-estado"
    prefix = "gcp"
  }
}

provider "google" {
  project               = local.projeto
  region                = "us-central1"
  billing_project       = local.projeto
  user_project_override = true
  default_labels        = local.etiquetas
}

locals {
  projeto     = "hubstry-app"
  etiquetas   = { projeto = "alexandria" }
  repositorio = "Hubstry-DeepTech/alexandria-sites"
  assunto     = "repo:Hubstry-DeepTech@218288586/alexandria-sites@1509988711:ref:refs/heads/main"
}

variable "conta_de_faturamento" {
  description = "Identificador da conta de faturamento. Informado na hora; não fica no repositório."
  type        = string
  sensitive   = true
}

resource "google_storage_bucket" "dados" {
  project                     = local.projeto
  name                        = "hubstry-app-alexandria-dados"
  location                    = "US-CENTRAL1"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  versioning {
    enabled = true
  }
  # Versões internas de um mesmo objeto. Os pacotes completos em versoes/ são cuidados por ferramentas/nuvem.py.
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = 30
      with_state                 = "ARCHIVED"
    }
    action {
      type = "Delete"
    }
  }
  lifecycle {
    prevent_destroy = true
  }
}

resource "google_bigquery_dataset" "alexandria" {
  dataset_id                 = "alexandria"
  location                   = "US"
  description                = "Dados da Alexandria, copiados do GitHub. As tabelas são criadas por ferramentas/nuvem.py."
  delete_contents_on_destroy = false
  lifecycle {
    prevent_destroy = true
  }
}

resource "google_service_account" "dados" {
  account_id   = "alexandria-dados"
  display_name = "Alexandria: envio e consulta de dados"
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "alexandria-github"
  display_name              = "Alexandria no GitHub"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "alexandria-dados"
  attribute_mapping = {
    "google.subject" = "assertion.sub"
  }
  attribute_condition = join(" && ", [
    "assertion.sub == '${local.assunto}'",
    "assertion.repository_id == '1509988711'",
    "assertion.job_workflow_ref == '${local.repositorio}/.github/workflows/dados.yml@refs/heads/main'",
  ])
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github" {
  service_account_id = google_service_account.dados.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principal://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/subject/${local.assunto}"
}

resource "google_storage_bucket_iam_member" "dados" {
  bucket = google_storage_bucket.dados.name
  role   = "roles/storage.objectUser"
  member = google_service_account.dados.member
}

resource "google_bigquery_dataset_iam_member" "dados" {
  project    = local.projeto
  dataset_id = google_bigquery_dataset.alexandria.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_service_account.dados.member
}

# Criar jobs só pode ser concedido no projeto. O papel pronto bigquery.user também permitiria criar conjuntos de dados.
resource "google_project_iam_custom_role" "jobs" {
  role_id     = "alexandria_jobs"
  title       = "Alexandria: executar e listar jobs do BigQuery"
  permissions = ["bigquery.jobs.create", "bigquery.jobs.list"]
}

resource "google_project_iam_member" "jobs" {
  project = local.projeto
  role    = "projects/${local.projeto}/roles/${google_project_iam_custom_role.jobs.role_id}"
  member  = google_service_account.dados.member
}

# Só avisa; não interrompe gastos. O valor é bruto, antes dos créditos.
resource "google_billing_budget" "alexandria" {
  billing_account = var.conta_de_faturamento
  display_name    = "Alexandria: alerta mensal bruto de R$ 30"
  budget_filter {
    projects               = ["projects/${local.projeto}"]
    labels                 = local.etiquetas
    calendar_period        = "MONTH"
    credit_types_treatment = "EXCLUDE_ALL_CREDITS"
  }
  amount {
    specified_amount {
      currency_code = "BRL"
      units         = "30"
    }
  }
  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 0.9
  }
  threshold_rules {
    threshold_percent = 1.0
  }
}

output "provedor_de_identidade" {
  value = google_iam_workload_identity_pool_provider.github.name
}

output "conta_de_servico" {
  value = google_service_account.dados.email
}
