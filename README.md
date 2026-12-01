# AWS Migrate and Modernize Lab

**Goal:** Learn AWS best-practice architecture, migration, modernization and Active Directory by taking one real application from "legacy on a server" to "cloud-native on AWS", with everything in code on GitHub.

**Primary region:** ap-south-1 (Mumbai) | **DR region:** ap-south-2 (Hyderabad)
**Sample app:** PetCare Clinic (Python Flask + MySQL monolith, included in `app/`), built to look like a legacy on-prem app.
**Duration:** about 8 weeks at 5-6 hrs/week

---

## Repo structure

```
aws-migrate-modernize-lab/
├── README.md
├── docs/
│   ├── 00-decisions/        # ADRs: one short file per design decision
│   ├── 01-hld/              # High-level designs (before / after / DR)
│   ├── 02-boq-cost/         # BoQ + AWS Pricing Calculator exports
│   └── 03-well-architected/ # WAR notes per phase
├── app/                     # Legacy PetCare app (Flask + MySQL)
├── tests/                   # Unit tests
├── deploy/ec2/              # Install scripts for the legacy EC2 server
├── iac/
│   ├── 00-bootstrap/        # state bucket, OIDC role, budgets
│   ├── 01-network/          # VPC, subnets, NAT, endpoints
│   ├── 02-directory/        # Active Directory
│   ├── 03-rehost/           # lift-and-shift version
│   ├── 04-replatform/       # RDS, ALB, Auto Scaling
│   └── 05-modernize/        # ECS Fargate, Aurora, events
└── .github/workflows/       # CI/CD pipelines
```

---

> **Start here:** [docs/10-deploy-legacy-on-ec2.md](docs/10-deploy-legacy-on-ec2.md) builds the legacy app on EC2. That is the "before" state for the migration.

## Phase 0: Foundation (Week 1)

1. **AWS account**: create a new, dedicated lab account. Enable MFA on root, then never use root again.
2. **Budget guardrail first**: AWS Budgets with alerts (e.g. a monthly cap you are comfortable with, alerts at 50/80/100%). Also enable Cost Anomaly Detection.
3. **Identity**: enable IAM Identity Center, create an admin user and permission set, and log in via `aws sso login` (no long-lived access keys).
4. **Laptop tools**: Git, VS Code, AWS CLI v2, Docker Desktop, Terraform (or OpenTofu), Python 3.12.
5. **GitHub**: create the repo, protect `main`, and use a PR workflow even when working alone.
6. **GitHub Actions to AWS via OIDC**: create an IAM OIDC provider and role so pipelines deploy without stored secrets.
7. **Terraform remote state**: S3 bucket with versioning and encryption, with locking.
8. **Rule for the whole project**: `terraform destroy` at the end of every session for anything expensive (NAT Gateway, Managed AD, RDS).

**Done when:** `terraform plan` runs from GitHub Actions through OIDC, and a budget alert exists.

## Phase 1: Architecture fundamentals (Week 2)

- Read the **6 pillars of the Well-Architected Framework** and run the free Well-Architected Tool on this workload; repeat after each phase.
- Design the network: VPC with public, private-app and private-data subnets across 2 AZs, VPC endpoints for S3 and others, and NAT only where needed.
- Landing-zone concepts: AWS Organizations, Control Tower, SCPs, a multi-account layout (management, security, shared services, workload). Read and draw it, even if you build only one account.
- Write your first ADRs (why this region, why this network layout).

**Done when:** HLD v1 of the *target* network is in `docs/01-hld/`.

## Phase 2: Active Directory (Weeks 3-4)

Build and compare the options:

| Option | Use when |
|---|---|
| AWS Managed Microsoft AD | Want AWS to run the DCs; needs trusts, GPO, LDAP apps |
| Self-managed AD on EC2 (2 DCs, 2 AZs) | Full control, existing AD forest to extend, specific schema needs |
| AD Connector | Only proxy to an existing on-prem AD |
| IAM Identity Center + AD | Workforce SSO to AWS accounts |

Lab steps:
1. Deploy Managed AD (2 AZs) via Terraform; note it is **not** free-tier, so destroy after sessions.
2. Point the VPC DHCP options set at the directory DNS.
3. Domain-join a Windows EC2 (and a Linux EC2) with SSM-based automatic join.
4. Create OUs, users, groups and a basic GPO; test login.
5. Connect it to IAM Identity Center and sign in to the AWS console with an AD user.
6. Build the self-managed variant: 2 DCs, AD Sites and Services per AZ, replication check with `repadmin`/`dcdiag`.
7. Hybrid simulation: a second VPC acting as "on-prem" with a Site-to-Site VPN or peering, then DNS conditional forwarders and a forest trust.
8. DR thinking: DC in a second region, replication, and RTO/RPO.

**Done when:** an app server authenticates users against AD and an HLD of the directory design is written.

## Phase 3: Migrate (Weeks 4-5)

Learn the **7 Rs** (retire, retain, relocate, rehost, repurchase, replatform, refactor) and the **Assess, Mobilize, Migrate and Modernize** flow.

1. **Simulate on-prem**: run PetCare + MariaDB on one EC2 instance in a separate "legacy" VPC (or a local VM). This is your source.
2. **Assess**: document dependencies and sizing, and estimate with the AWS Pricing Calculator (output goes to `docs/02-boq-cost/`).
3. **Rehost**: use AWS Application Migration Service (MGN) to replicate and cut over the server into the target VPC.
4. **Replatform the database**: use AWS DMS to move MySQL to RDS (Multi-AZ). Practice the cutover and rollback plan.
5. **Replatform the app tier**: ALB + Auto Scaling group + launch template, secrets in Secrets Manager, logs in CloudWatch.

**Done when:** the app runs behind an ALB on RDS with no dependency on the legacy server.

## Phase 4: Modernize (Weeks 5-7)

1. **Containerize**: write the Dockerfile, push to ECR, and scan the image.
2. **Run on ECS Fargate** (start here; consider EKS later) behind the ALB.
3. **CI/CD**: GitHub Actions builds, tests, pushes to ECR, and deploys through OIDC, with a manual approval gate for prod.
4. **Data modernization**: RDS to Aurora; add ElastiCache for hot reads.
5. **Strangler-fig pattern**: carve out one capability (e.g. visits or notifications) into a small service, using API Gateway + Lambda or a second ECS service, and route traffic gradually.
6. **Event-driven**: SQS/SNS/EventBridge for async work.
7. **Observability**: CloudWatch dashboards and alarms, X-Ray or OpenTelemetry tracing.

**Done when:** the app is containerized, deployed by pipeline, and one function has been extracted.

## Phase 5: Secure, resilient, cost-optimized (Week 8)

- **Security**: KMS encryption everywhere, WAF on the ALB, GuardDuty, Security Hub, AWS Config rules, least-privilege IAM reviewed with Access Analyzer.
- **Resilience**: AWS Backup, a pilot-light DR from Mumbai to Hyderabad, and a tested restore with measured RTO/RPO.
- **Cost**: tagging strategy, Savings Plans concepts, right-sizing, and a final cost comparison of before vs after.
- **Final Well-Architected review** and a one-page summary of improvements across the pillars.

## Phase 6: Package it

Produce the artifacts a client would receive: before and after HLD, migration runbook, cutover plan, BoQ with cost estimate, and risks and assumptions. This is also your portfolio.

---

## Working rules

- Everything through IaC and pull requests; no console-only changes.
- One ADR per major decision.
- Tag every resource: `Project=migrate-lab`, `Owner=<you>`, `Env=<lab>`.
- Destroy expensive resources after each session.

## Progress tracker

- [ ] Phase 0: Foundation
- [ ] Phase 1: Architecture fundamentals
- [ ] Phase 2: Active Directory
- [ ] Phase 3: Migrate
- [ ] Phase 4: Modernize
- [ ] Phase 5: Secure, resilient, cost-optimized
- [ ] Phase 6: Package
