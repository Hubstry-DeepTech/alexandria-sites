# Recursos da Alexandria no projeto innate-gizmo-464917-m6, que recebe os créditos de startup e abriga outras frentes.
# Nada aqui altera cotas, orçamentos ou recursos delas.
terraform {
  required_version = "~> 1.13.13"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
  backend "gcs" {
    bucket = "innate-gizmo-464917-m6-alexandria-estado"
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
  projeto     = "innate-gizmo-464917-m6"
  etiquetas   = { projeto = "alexandria" }
  repositorio = "Hubstry-DeepTech/alexandria-sites"
  assunto     = "repo:Hubstry-DeepTech@218288586/alexandria-sites@1509988711:ref:refs/heads/main"
}

variable "conta_de_faturamento" {
  description = "Identificador da conta de faturamento. Informado na hora; não fica no repositório."
  type        = string
  sensitive   = true
}

variable "numero_do_projeto" {
  description = "Número do innate-gizmo-464917-m6. Com ele, a trava lê no plano quem poderá entrar."
  type        = string
  validation {
    condition     = can(regex("^[0-9]+$", var.numero_do_projeto))
    error_message = "O número do projeto só tem algarismos."
  }
}

resource "google_storage_bucket" "dados" {
  project                     = local.projeto
  name                        = "innate-gizmo-464917-m6-alexandria-dados"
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
  service_account_id = "projects/${local.projeto}/serviceAccounts/${google_service_account.dados.email}"
  role               = "roles/iam.workloadIdentityUser"
  member             = "principal://iam.googleapis.com/projects/${var.numero_do_projeto}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github.workload_identity_pool_id}/subject/${local.assunto}"
}

# Ler, listar e criar valem para o bucket todo. Trocar e apagar, só em versoes/: o registro de consumo, em controle/, só cresce.
resource "google_storage_bucket_iam_member" "ler" {
  bucket = google_storage_bucket.dados.name
  role   = "roles/storage.objectViewer"
  member = google_service_account.dados.member
}

resource "google_storage_bucket_iam_member" "criar" {
  bucket = google_storage_bucket.dados.name
  role   = "roles/storage.objectCreator"
  member = google_service_account.dados.member
}

resource "google_storage_bucket_iam_member" "limpar" {
  bucket = google_storage_bucket.dados.name
  role   = "roles/storage.objectUser"
  member = google_service_account.dados.member
  condition {
    title      = "somente versoes"
    expression = "resource.name.startsWith(\"projects/_/buckets/innate-gizmo-464917-m6-alexandria-dados/objects/versoes/\")"
  }
}

resource "google_bigquery_dataset_iam_member" "dados" {
  project    = local.projeto
  dataset_id = google_bigquery_dataset.alexandria.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_service_account.dados.member
}

# Criar jobs só pode ser concedido no projeto, e já permite listar os próprios. bigquery.jobs.list fica de fora: mostraria
# metadados dos jobs das outras frentes. O papel pronto bigquery.user também permitiria criar conjuntos de dados.
resource "google_project_iam_custom_role" "jobs" {
  role_id     = "alexandria_jobs"
  title       = "Alexandria: executar jobs do BigQuery"
  permissions = ["bigquery.jobs.create"]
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
