# Recursos de dados da Alexandria na AWS. O papel e o bucket que publicam os sites não aparecem aqui.
terraform {
  required_version = "~> 1.13.13"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
  backend "gcs" {
    bucket = "innate-gizmo-464917-m6-alexandria-estado"
    prefix = "aws"
  }
}

provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [local.conta]
  default_tags {
    tags = { "hubstry:alexandria" = "dados" }
  }
}

locals {
  conta  = "000185047928"
  github = "token.actions.githubusercontent.com"
  bucket = "hubstry-alexandria-dados"
  # Escrito por extenso para que as políticas apareçam inteiras no plano e a trava possa lê-las
  arn      = "arn:aws:s3:::${local.bucket}"
  catalogo = "arn:aws:glue:us-east-1:${local.conta}"
}

variable "email_do_alerta" {
  description = "E-mail que recebe o alerta de gasto. Informado na hora; não fica no repositório."
  type        = string
  sensitive   = true
}

resource "aws_s3_bucket" "dados" {
  bucket        = local.bucket
  force_destroy = false
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "dados" {
  bucket = aws_s3_bucket.dados.bucket
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "dados" {
  bucket                  = aws_s3_bucket.dados.bucket
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "dados" {
  bucket = aws_s3_bucket.dados.bucket
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "dados" {
  bucket = aws_s3_bucket.dados.bucket
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Versões internas de um mesmo objeto. Os pacotes completos em versoes/ são cuidados por ferramentas/nuvem.py.
resource "aws_s3_bucket_lifecycle_configuration" "dados" {
  bucket     = aws_s3_bucket.dados.bucket
  depends_on = [aws_s3_bucket_versioning.dados]
  rule {
    id     = "versoes-antigas"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = 30
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
  # Respostas das consultas, inclusive as parciais de consultas canceladas: não têm uso depois de lidas
  rule {
    id     = "resultados-do-athena"
    status = "Enabled"
    filter {
      prefix = "athena/resultados/"
    }
    expiration {
      days = 1
    }
    noncurrent_version_expiration {
      noncurrent_days = 1
    }
  }
}

data "aws_iam_policy_document" "bucket" {
  statement {
    sid       = "SomenteConexaoCifrada"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [local.arn, "${local.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
  # O registro de consumo só cresce: nem um administrador troca um arquivo dele por engano
  statement {
    sid       = "RegistroDeConsumoSoCresce"
    effect    = "Deny"
    actions   = ["s3:PutObject"]
    resources = ["${local.arn}/controle/*", "${local.arn}/selos/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Null"
      variable = "s3:if-none-match"
      values   = ["true"]
    }
  }
}

resource "aws_s3_bucket_policy" "dados" {
  bucket     = aws_s3_bucket.dados.bucket
  policy     = data.aws_iam_policy_document.bucket.json
  depends_on = [aws_s3_bucket_public_access_block.dados]
}

# O provedor de identidade do GitHub já existe na conta e é usado pelos sites; aqui ele só é citado.
data "aws_iam_policy_document" "confianca" {
  statement {
    sid     = "SomenteFluxoDeDadosNaMain"
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = ["arn:aws:iam::${local.conta}:oidc-provider/${local.github}"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.github}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.github}:sub"
      values   = ["repo:Hubstry-DeepTech@218288586/alexandria-sites@1509988711:ref:refs/heads/main"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.github}:repository_id"
      values   = ["1509988711"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.github}:job_workflow_ref"
      values   = ["Hubstry-DeepTech/alexandria-sites/.github/workflows/dados.yml@refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "dados" {
  name                 = "github-alexandria-dados"
  description          = "Envio dos dados da Alexandria pelo fluxo dados.yml"
  assume_role_policy   = data.aws_iam_policy_document.confianca.json
  max_session_duration = 3600
}

# Catálogo e grupo de trabalho próprios: as consultas daqui não alcançam tabelas, resultados nem limites de outras frentes.
resource "aws_glue_catalog_database" "alexandria" {
  name        = "alexandria"
  description = "Dados da Alexandria, copiados do GitHub. As tabelas são criadas por ferramentas/nuvem.py."
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_athena_workgroup" "alexandria" {
  name          = "alexandria"
  description   = "Consultas da Alexandria: teto de 1 GB por consulta e resultados em bucket privado"
  state         = "ENABLED"
  force_destroy = false
  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = false
    requester_pays_enabled             = false
    bytes_scanned_cutoff_per_query     = 1000000000
    result_configuration {
      output_location       = "s3://${local.bucket}/athena/resultados/"
      expected_bucket_owner = local.conta
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

# Sem s3:DeleteObjectVersion: o que o fluxo apagar continua recuperável por 30 dias. Em controle/, não apaga nada.
data "aws_iam_policy_document" "dados" {
  statement {
    sid       = "ListarSoAsPastasDoFluxo"
    actions   = ["s3:ListBucket"]
    resources = [local.arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["versoes/*", "athena/*", "controle/*", "selos/*"]
    }
  }
  statement {
    sid       = "LocalizarOBucket"
    actions   = ["s3:GetBucketLocation"]
    resources = [local.arn]
  }
  statement {
    sid       = "LerGravarELimparDados"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${local.arn}/versoes/*", "${local.arn}/athena/dados/*"]
  }
  statement {
    sid       = "LerEGravarSemApagar"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${local.arn}/athena/ativa/*", "${local.arn}/athena/resultados/*", "${local.arn}/controle/*", "${local.arn}/selos/*"]
  }
  statement {
    sid = "ConsultarSoNoProprioGrupo"
    actions = [
      "athena:BatchGetQueryExecution",
      "athena:GetQueryExecution",
      "athena:GetQueryResults",
      "athena:GetWorkGroup",
      "athena:ListQueryExecutions",
      "athena:StartQueryExecution",
      "athena:StopQueryExecution",
    ]
    resources = ["arn:aws:athena:us-east-1:${local.conta}:workgroup/alexandria"]
  }
  statement {
    sid = "SoOCatalogoDaAlexandria"
    actions = [
      "glue:CreateTable",
      "glue:GetDatabase",
      "glue:GetTable",
      "glue:GetTables",
      "glue:UpdateTable",
    ]
    resources = ["${local.catalogo}:catalog", "${local.catalogo}:database/alexandria", "${local.catalogo}:table/alexandria/*"]
  }
}

resource "aws_iam_role_policy" "dados" {
  name   = "dados-alexandria"
  role   = aws_iam_role.dados.name
  policy = data.aws_iam_policy_document.dados.json
}

# Só avisa; não interrompe gastos. O filtro depende de a etiqueta "hubstry:alexandria" estar ativa no faturamento.
resource "aws_budgets_budget" "alexandria" {
  name         = "alexandria-alerta-mensal-bruto"
  budget_type  = "COST"
  limit_amount = "10"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  cost_filter {
    name   = "TagKeyValue"
    values = ["user:hubstry:alexandria$dados"]
  }
  cost_types {
    include_credit = false
    include_refund = false
  }
  dynamic "notification" {
    for_each = [50, 90, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.email_do_alerta]
    }
  }
}

output "papel" {
  value = aws_iam_role.dados.arn
}
