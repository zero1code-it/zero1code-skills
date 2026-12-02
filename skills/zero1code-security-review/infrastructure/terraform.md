<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# Terraform / IaC Security Patterns

## Overview

Infrastructure as Code turns a misconfiguration into a repeatable, reviewed-and-merged mistake: one bad block can open a database to the internet in every environment. Review `.tf`, `.tfvars`, `.tf.json`, module calls, backend configuration and CI steps that run `terraform`. AWS examples come first; short Azure and GCP equivalents follow where the risk differs.

Report only what is exploitable from the code as written. Resource values that come from variables must be traced to their defaults and to the `.tfvars` files actually used per environment before you flag them. Do not run `terraform`, cloud CLIs or scanners unless the user asks; the commands below are illustrations and the grep patterns at the end are the primary tool.

---

## Secrets in Code, Variables and State

### Hardcoded credentials

```hcl
# VULNERABLE: static credentials in the provider block
provider "aws" {
  region     = "eu-west-1"
  access_key = "AKIAXXXXXXXXXXXXXXXX"
  secret_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
}

# VULNERABLE: secret as a literal in a resource
resource "aws_db_instance" "main" {
  username = "admin"
  password = "Summer2024!"
}

# SAFE: credentials come from the environment / role, never from the repo
provider "aws" {
  region = "eu-west-1"   # auth via env vars, shared profile or OIDC role
}

# SAFE: let the service generate and store the secret
resource "aws_db_instance" "main" {
  username                    = "admin"
  manage_master_user_password = true   # stored in Secrets Manager
}
```

### Secret variables with defaults

```hcl
# VULNERABLE: real value as the default, committed to the repo
variable "db_password" {
  type    = string
  default = "Summer2024!"
}

# SAFE: no default, marked sensitive, supplied at run time
variable "db_password" {
  type      = string
  sensitive = true
}
```

`sensitive = true` only hides the value in plan/apply output. It does NOT keep it out of the state file (see below), so treat it as hygiene, not protection.

### `.tfvars` files

```hcl
# terraform.tfvars  -- FLAG when committed and containing real secrets
db_password = "Summer2024!"
api_token   = "ghp_xxxxxxxxxxxxxxxxxxxx"
```

- `*.auto.tfvars` and `terraform.tfvars` are loaded automatically, so a committed one is always in effect.
- Check `.gitignore` for `*.tfvars`, `*.tfstate*`, `.terraform/`. A real `terraform.tfstate` committed to the repo is a critical finding (it holds plaintext secrets and resource IDs).
- Placeholder values (`changeme`, `example`, `REPLACE_ME`, empty strings) are not findings.

### State file exposure

State stores resource attributes in plaintext, including generated passwords, private keys (`tls_private_key`), and database credentials.

```hcl
# VULNERABLE: local state committed or shared; no locking, no encryption
terraform {
  backend "local" {}
}

# VULNERABLE: remote state bucket without encryption or access controls
terraform {
  backend "s3" {
    bucket  = "company-tfstate"
    key     = "prod/terraform.tfstate"
    region  = "eu-west-1"
    encrypt = false
  }
}

# SAFE: encrypted, locked, versioned bucket with restricted access
terraform {
  backend "s3" {
    bucket         = "company-tfstate"
    key            = "prod/terraform.tfstate"
    region         = "eu-west-1"
    encrypt        = true
    kms_key_id     = "alias/tfstate"
    dynamodb_table = "tfstate-lock"   # or use_lockfile on recent versions
  }
}
```

Also check the state bucket itself, if it is defined in the same repo: public access block enabled, versioning on, bucket policy limited to the pipeline role. Azure equivalent: `azurerm` backend on a storage account without public blob access. GCP: `gcs` backend with uniform bucket-level access and no `allUsers` binding.

Sensitive data can also leak through `output` blocks:

```hcl
# VULNERABLE: secret printed in logs and stored in state output
output "db_password" {
  value = aws_db_instance.main.password
}

# SAFE: marked sensitive (still in state, hidden from CLI output)
output "db_password" {
  value     = aws_db_instance.main.password
  sensitive = true
}
```

---

## Public Exposure

### Network access on admin and data ports

```hcl
# VULNERABLE: SSH/RDP open to the whole internet
resource "aws_security_group_rule" "ssh" {
  type              = "ingress"
  from_port         = 22
  to_port           = 22
  protocol          = "tcp"
  cidr_blocks       = ["0.0.0.0/0"]
  security_group_id = aws_security_group.app.id
}

# VULNERABLE: all ports, all sources
resource "aws_security_group" "wide_open" {
  ingress {
    from_port   = 0
    to_port     = 65535
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    ipv6_cidr_blocks = ["::/0"]
  }
}

# SAFE: limited to a bastion / corporate range or another security group
ingress {
  from_port       = 22
  to_port         = 22
  protocol        = "tcp"
  security_groups = [aws_security_group.bastion.id]
}
```

Flag `0.0.0.0/0` or `::/0` ingress on 22, 3389, 3306, 5432, 1433, 6379, 27017, 9200, 2375, 10250, or on a range that includes them (`from_port = 0`). Ports 80 and 443 on an internet-facing load balancer are expected.

Azure: `azurerm_network_security_rule` with `source_address_prefix = "*"` (or `Internet`) and `access = "Allow"` on admin ports. GCP: `google_compute_firewall` with `source_ranges = ["0.0.0.0/0"]` on admin ports.

### Public object storage

```hcl
# VULNERABLE: public ACL
resource "aws_s3_bucket_acl" "data" {
  bucket = aws_s3_bucket.data.id
  acl    = "public-read"
}

# VULNERABLE: bucket policy granting read to everyone, on a bucket with non-public data
resource "aws_s3_bucket_policy" "data" {
  bucket = aws_s3_bucket.data.id
  policy = jsonencode({
    Statement = [{
      Effect    = "Allow"
      Principal = "*"
      Action    = ["s3:GetObject"]
      Resource  = "${aws_s3_bucket.data.arn}/*"
    }]
  })
}

# VULNERABLE: public access block explicitly turned off
resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

# SAFE
resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Equivalents:
- Azure: `allow_nested_items_to_be_public = true` on `azurerm_storage_account`, or `container_access_type = "blob"` / `"container"` on a container.
- GCP: `google_storage_bucket_iam_member` / `_binding` with member `allUsers` or `allAuthenticatedUsers`; `public_access_prevention = "inherited"` combined with such a binding.

### Public databases and endpoints

```hcl
# VULNERABLE: database reachable from the internet
resource "aws_db_instance" "main" {
  publicly_accessible = true
}

# VULNERABLE: image shared with every AWS account
resource "aws_ami_launch_permission" "public" {
  image_id = aws_ami.golden.id
  group    = "all"
}

# VULNERABLE: managed Kubernetes / search / cache API open to the world
resource "aws_eks_cluster" "main" {
  vpc_config {
    endpoint_public_access = true
    public_access_cidrs    = ["0.0.0.0/0"]
  }
}

# SAFE
publicly_accessible = false
```

Azure: `public_network_access_enabled = true` on SQL, storage, Key Vault with an open firewall. GCP: `google_sql_database_instance` with `authorized_networks { value = "0.0.0.0/0" }` or `ipv4_enabled = true` with no restriction.

Also check instances that get a public address without a reason: `associate_public_ip_address = true` on private-tier hosts, and EC2 `metadata_options` with `http_tokens = "optional"` (IMDSv1 enabled, which turns any SSRF into credential theft). Prefer `http_tokens = "required"`.

---

## IAM and Permissions

### Wildcards

```hcl
# VULNERABLE: full admin for a workload
data "aws_iam_policy_document" "app" {
  statement {
    effect    = "Allow"
    actions   = ["*"]
    resources = ["*"]
  }
}

# VULNERABLE: whole service, all resources
actions   = ["s3:*"]
resources = ["*"]

# VULNERABLE: AWS managed admin policy attached to a service role
resource "aws_iam_role_policy_attachment" "admin" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

# SAFE: scoped actions and resources
actions   = ["s3:GetObject", "s3:PutObject"]
resources = ["${aws_s3_bucket.uploads.arn}/*"]
```

Judge by the role's purpose. `Resource = "*"` is unavoidable for some actions (for example `ec2:Describe*`, `logs:CreateLogGroup` in some patterns, `sts:GetCallerIdentity`): read-only describe calls with a wildcard resource are not findings.

### Privilege escalation primitives

```hcl
# VULNERABLE: iam:PassRole on every role, combined with a compute-creating action
statement {
  actions   = ["iam:PassRole", "ec2:RunInstances"]
  resources = ["*"]
}

# Other escalation-capable actions on Resource "*":
#   iam:CreatePolicyVersion, iam:SetDefaultPolicyVersion, iam:AttachRolePolicy,
#   iam:PutRolePolicy, iam:UpdateAssumeRolePolicy, iam:CreateAccessKey,
#   lambda:UpdateFunctionCode, sts:AssumeRole on "*"

# SAFE: PassRole limited to one role and one service
statement {
  actions   = ["iam:PassRole"]
  resources = [aws_iam_role.task.arn]
  condition {
    test     = "StringEquals"
    variable = "iam:PassedToService"
    values   = ["ecs-tasks.amazonaws.com"]
  }
}
```

### Trust policies

```hcl
# VULNERABLE: any AWS principal (any account) may assume the role
assume_role_policy = jsonencode({
  Statement = [{
    Effect    = "Allow"
    Action    = "sts:AssumeRole"
    Principal = { AWS = "*" }
  }]
})

# VULNERABLE: OIDC trust (GitHub Actions etc.) without a subject condition
# -> any repository using that provider can assume the role

# SAFE: specific account/role, or OIDC with `sub` pinned to repo and branch
condition {
  test     = "StringEquals"
  variable = "token.actions.githubusercontent.com:sub"
  values   = ["repo:my-org/my-repo:ref:refs/heads/main"]
}
```

Azure: `azurerm_role_assignment` with `role_definition_name = "Owner"` or `"Contributor"` at subscription scope for an application identity. GCP: `roles/owner`, `roles/editor`, or `roles/iam.serviceAccountTokenCreator` bound to broad members or to `allUsers`.

---

## Encryption

```hcl
# VULNERABLE: storage not encrypted
resource "aws_ebs_volume" "data" {
  encrypted = false
}
resource "aws_db_instance" "main" {
  storage_encrypted = false
}

# VULNERABLE: plain HTTP listener that serves traffic instead of redirecting
resource "aws_lb_listener" "http" {
  port     = 80
  protocol = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

# VULNERABLE: outdated TLS policy
ssl_policy = "ELBSecurityPolicy-2016-08"

# VULNERABLE: bucket policy that allows non-TLS access with no deny
# (check for a Deny with aws:SecureTransport = false on sensitive buckets)

# SAFE
encrypted         = true
kms_key_id        = aws_kms_key.data.arn
storage_encrypted = true
# listener on 443 with a current policy, port 80 redirecting:
default_action {
  type = "redirect"
  redirect {
    port        = "443"
    protocol    = "HTTPS"
    status_code = "HTTP_301"
  }
}
```

Note the context: S3 now encrypts new objects by default, so a missing `aws_s3_bucket_server_side_encryption_configuration` is a weak finding. Unencrypted RDS, EBS, EFS, SQS/SNS holding sensitive data, and `enable_https_traffic_only = false` (Azure) / `require_ssl = false` (GCP Cloud SQL) are stronger. Disabling key rotation on a customer-managed KMS key (`enable_key_rotation = false`) is low severity: mention only if the review is about encryption.

---

## Logging and Detection

```hcl
# VULNERABLE: audit trail disabled or incomplete
resource "aws_cloudtrail" "main" {
  enable_logging                = false
  is_multi_region_trail         = false
  enable_log_file_validation    = false
}

# VULNERABLE: no VPC flow logs / no access logs on sensitive resources
# (look for aws_vpc without a matching aws_flow_log, aws_s3_bucket without logging
#  on a bucket that is meant to hold audit data)

# VULNERABLE: log group with no retention that stores audit data is low severity;
# a logging bucket that is itself public is high severity.

# SAFE
resource "aws_cloudtrail" "main" {
  is_multi_region_trail      = true
  enable_log_file_validation = true
  kms_key_id                 = aws_kms_key.trail.arn
}
```

Azure: no `azurerm_monitor_diagnostic_setting` for Key Vault / SQL. GCP: `google_project_iam_audit_config` missing, or `google_compute_subnetwork` without `log_config`. Missing logging is defense in depth: report it only when the user asked for a compliance-style review or when the resource clearly is the audit trail itself being switched off.

---

## Supply Chain: Providers, Modules and Provisioners

### Versions and sources

```hcl
# VULNERABLE: unpinned provider and module (a new release or a hijacked source changes your infra)
terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}
module "network" {
  source = "github.com/some-user/terraform-network"   # default branch, unpinned
}

# VULNERABLE: module fetched over plain HTTP or from a mutable branch
module "x" {
  source = "git::http://example.com/mod.git?ref=main"
}

# SAFE: pinned version / commit, official namespaces
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.40" }
  }
}
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.5.1"
}
module "internal" {
  source = "git::https://git.example.com/infra/mod.git?ref=a1b2c3d4e5f6"
}
```

Also check that `.terraform.lock.hcl` is committed (provider hashes). A provider from an unknown namespace (`source = "someone-random/aws"`) is worth a "Needs Verification" note.

### Provisioners and external data

```hcl
# VULNERABLE: shell command built from an input that an attacker or a less-trusted
# team can influence (variable from a PR, a data source, a tag read from the cloud)
resource "null_resource" "setup" {
  provisioner "local-exec" {
    command = "./deploy.sh ${var.branch_name}"
  }
}

# VULNERABLE: arbitrary program executed at plan time
data "external" "lookup" {
  program = ["bash", "-c", "./lookup.sh ${var.name}"]
}

# SAFE: values passed through environment, not interpolated into the command string
provisioner "local-exec" {
  command     = "./deploy.sh"
  environment = { BRANCH = var.branch_name }
}
```

`local-exec` and `data "external"` run on the machine executing Terraform (often a CI runner holding cloud credentials). Flag them when the interpolated value is controllable by an untrusted party (a fork PR variable, a value read from a data source other people can write). Constants, or values from the same trusted repo, are not findings; also note that provisioners are a last resort in the HashiCorp docs, which is a style comment, not a vulnerability.

`remote-exec` with `connection { password = "..." }` or `host_key` checks disabled: flag the hardcoded password; missing host key verification is Medium at most.

### CI running Terraform

- `terraform apply -auto-approve` on a `pull_request` event from forks, or plans run on untrusted code with production credentials: High. Hand GitHub Actions specifics to the dedicated workflow review (see `references/supply-chain.md`).
- Remote state read access given to anyone who can open a PR leaks every secret in state.

---

## Network Defaults

```hcl
# VULNERABLE: workloads placed in the default VPC / default security group
resource "aws_default_vpc" "default" {}
resource "aws_instance" "app" {
  vpc_security_group_ids = [aws_default_security_group.default.id]
}

# VULNERABLE: default security group left with allow-all rules
resource "aws_default_security_group" "default" {
  ingress {
    protocol  = "-1"
    self      = false
    from_port = 0
    to_port   = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# SAFE: dedicated VPC; default security group locked down with no rules
resource "aws_default_security_group" "default" {
  vpc_id = aws_vpc.main.id   # no ingress/egress blocks = all traffic denied
}
```

Unrestricted egress (`0.0.0.0/0` on all ports) is the AWS default for new security groups and is common; do not flag it by itself.

---

## Do Not Flag

- **Intentionally public website buckets**: a bucket named for a static site (`website`, `static`, `assets`, `cdn`) with `aws_s3_bucket_website_configuration`, or fronted by CloudFront, serving public content. Flag only if it also holds non-public data or allows `s3:PutObject` / `s3:DeleteObject` to everyone.
- **Public load balancers and CDNs** listening on 80/443, and security groups for them opening only those ports.
- **Dev, sandbox and ephemeral environments clearly marked as such** (`environment = "dev"`, a `sandbox/` or `examples/` directory, workspace names) when they hold no real data and have no path to production. Say so as a note, not a finding. If a "dev" tfvars is reused by the production workspace, that changes the answer.
- **Test fixtures, module examples and documentation snippets** (`examples/`, `test/`, `*.md`).
- **Placeholder secrets**: `changeme`, `example`, `<password>`, `var.something` with no default, values read from `data.aws_secretsmanager_secret_version`, SSM parameters or Vault.
- **`sensitive = true` missing on non-secret values**, and missing tags, naming or cost-allocation conventions.
- **Wildcard resources on read-only describe/list actions**, or wildcard actions inside a `Deny` statement.
- **Values from variables whose callers all pass safe values**: trace `.tfvars` and module calls before flagging a variable-driven CIDR or boolean.
- **Missing optional hardening** (key rotation, versioning on a non-critical bucket, retention periods): low confidence, do not report.

## Flag These (Critical / High)

- Real cloud credentials, private keys or passwords committed in `.tf`, `.tfvars` or a `terraform.tfstate` file.
- `0.0.0.0/0` ingress to SSH, RDP, database, cache, search, Docker or kubelet ports on a host holding real data.
- Public ACL / `Principal = "*"` on a bucket or container that stores non-public data; `publicly_accessible = true` on a production database.
- `Action = "*"` with `Resource = "*"` (or `AdministratorAccess`) on a workload role; `iam:PassRole` on `*` with compute creation; trust policy `Principal = { AWS = "*" }`; OIDC trust with no `sub` condition.
- State backend without encryption or reachable by anyone, with secrets in the state.
- `local-exec` / `data "external"` interpolating an untrusted input, or running with deployment credentials on forked-PR code.
- Unencrypted storage for sensitive data; plain HTTP listener forwarding traffic with credentials.

---

## Grep Patterns

```bash
# Hardcoded credentials
grep -rnE "(access_key|secret_key|password|token|private_key)\s*=\s*\"[^\"$]{6,}\"" --include=*.tf --include=*.tfvars .
grep -rnE "AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY" --include=*.tf --include=*.tfvars --include=*.tfstate .

# State files and tfvars in the repo
git ls-files | grep -E "\.tfstate|\.tfvars$|\.auto\.tfvars"

# Variables with secret-like names and a default or no sensitive flag
grep -rnE -A4 "variable \"[a-z_]*(password|secret|token|key)[a-z_]*\"" --include=*.tf .

# World-open network rules
grep -rnE "0\.0\.0\.0/0|::/0" --include=*.tf .
grep -rnE "source_address_prefix\s*=\s*\"(\*|Internet)\"" --include=*.tf .

# Public storage and databases
grep -rnE "public-read|public-read-write|allUsers|allAuthenticatedUsers|publicly_accessible\s*=\s*true|block_public_(acls|policy)\s*=\s*false|container_access_type\s*=\s*\"(blob|container)\"" --include=*.tf .

# IAM wildcards
grep -rnE "\"(\*|[a-z0-9-]+:\*)\"" --include=*.tf .
grep -rnE "AdministratorAccess|iam:PassRole|Principal\s*=\s*(\"\*\"|\{\s*AWS\s*=\s*\"\*\")" --include=*.tf .

# Encryption / TLS / metadata service off
grep -rnE "(encrypted|storage_encrypted|encrypt)\s*=\s*false|http_tokens\s*=\s*\"optional\"|ssl_policy\s*=\s*\"ELBSecurityPolicy-(2016|TLS-1-0)" --include=*.tf .

# Logging off
grep -rnE "enable_logging\s*=\s*false|enable_log_file_validation\s*=\s*false" --include=*.tf .

# Unpinned modules and providers
grep -rnE "source\s*=\s*\"(git::|github\.com|http://)" --include=*.tf . | grep -v "ref=[0-9a-f]\{7,\}"
grep -rn "required_providers" --include=*.tf . ; ls .terraform.lock.hcl

# Provisioners and external data
grep -rnE "provisioner \"(local-exec|remote-exec)\"|data \"external\"" --include=*.tf .
grep -rnE "command\s*=.*\\$\{(var|local|data)\." --include=*.tf .

# Default network objects
grep -rnE "aws_default_vpc|aws_default_security_group|default_network|\"default\"" --include=*.tf .
```

---

## Testing Checklist

- [ ] No credentials, keys or real secrets in `.tf`, `.tfvars` or committed state
- [ ] Secret variables have no default and use `sensitive = true`
- [ ] Remote state is encrypted, locked, versioned and access-restricted
- [ ] No `0.0.0.0/0` / `::/0` on admin or data ports (unless a justified public service)
- [ ] Buckets/containers with non-public data block public access
- [ ] No `Action = "*"` on `Resource = "*"`, no unscoped `iam:PassRole`
- [ ] Trust policies name specific principals; OIDC trust pins `sub`
- [ ] Storage encrypted, listeners use TLS, IMDSv2 required
- [ ] Audit logging (CloudTrail or equivalent) enabled where it is defined
- [ ] Providers and modules pinned, lock file committed
- [ ] `local-exec` / `external` do not interpolate untrusted input
- [ ] Workloads not placed in the default VPC / default security group

---

## References

- [OWASP Infrastructure as Code Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Terraform: Sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform: Input variables (sensitive)](https://developer.hashicorp.com/terraform/language/values/variables)
- [AWS IAM security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
