# Step 1: Run the legacy app on EC2

You are building the **"before" picture**. This one server is your on-prem stand-in:

```
Browser -> nginx :80 -> gunicorn :5000 (Flask) -> MariaDB (localhost)
                                  \-> photos on local disk (/opt/petcare/uploads)
```

Why this is "legacy" (and what we fix later):

| Legacy trait | Problem | Fixed in |
|---|---|---|
| DB on the same server | Cannot scale or fail over | Phase 3: RDS via DMS |
| Photos on local disk | Cannot run 2 servers, lost if disk dies | Phase 4: S3 |
| Secrets in `/opt/petcare/.env` | Plain text on disk | Phase 3: Secrets Manager |
| Single instance, manual deploy | No HA, no pipeline | Phases 3-4: ALB/ASG, ECS, CI/CD |

## A. Push to GitHub (laptop)

```bash
cd aws-migrate-modernize-lab
git init -b main
git add .
git commit -m "Legacy PetCare monolith + CI + EC2 deploy scripts"
# create an empty repo named aws-migrate-modernize-lab on github.com first, then:
git remote add origin https://github.com/<your-user>/aws-migrate-modernize-lab.git
git push -u origin main
```

Open the **Actions** tab: the CI run should go green (unit tests, then a smoke test against a real MySQL 8).

> Keep the repo **public** for the lab so the EC2 box can `git clone` without credentials. Nothing secret is in the repo (`.env` is git-ignored and generated on the server).

## B. Launch the EC2 instance (AWS console, region ap-south-1)

| Setting | Value |
|---|---|
| AMI | Amazon Linux 2023 |
| Type | t3.small (t3.micro works, but MariaDB is tight) |
| Key pair | Create one, or skip it and use **Session Manager** |
| Network | Default VPC is fine for Step 1 |
| Security group | Inbound **HTTP 80 from your IP only**. SSH 22 from your IP only (or no SSH if using Session Manager) |
| Storage | 20 GB gp3 |
| Tags | `Project=migrate-lab`, `Env=legacy` |

Never open port 80 or 22 to `0.0.0.0/0` for this lab.

## C. Install the app on the instance

Connect (EC2 Instance Connect or SSH), then:

```bash
curl -fsSL https://raw.githubusercontent.com/<your-user>/aws-migrate-modernize-lab/main/deploy/ec2/setup.sh -o setup.sh
sudo REPO_URL=https://github.com/<your-user>/aws-migrate-modernize-lab.git bash setup.sh
```

The script installs nginx, MariaDB and Python, loads the schema and sample data, creates the systemd service, and finishes with a `/health` check.

Open `http://<EC2-public-IP>/`. You should see three sample owners.

## D. Verify (this is your migration baseline)

1. Browse owners, open a pet, add a visit.
2. Add a pet **with a photo**, and confirm it shows up.
3. On the server, record the baseline for the migration assessment:
   ```bash
   ls -la /opt/petcare/uploads        # the files that must move to S3 later
   mysql -uroot petcare -e "SELECT COUNT(*) FROM owners; SELECT COUNT(*) FROM pets; SELECT COUNT(*) FROM visits;"
   sudo systemctl status petcare nginx mariadb --no-pager
   ```
4. Save the counts in `docs/01-hld/legacy-baseline.md`. After migration, the numbers must match.

## E. Deploy a change (the legacy way)

1. Edit code on your laptop, commit, push to `main`.
2. On the server: `sudo bash /opt/petcare/repo/deploy/ec2/update.sh`

This manual step is what CI/CD replaces in Phase 4.

## F. Cost control

Stop the instance when you finish a session (`Instance state -> Stop`). Storage still costs a little; stopped compute does not. When Phase 3 starts, you need this instance running as the migration **source**.

## Done when

- [ ] GitHub Actions is green
- [ ] App loads on the EC2 public IP and the photo upload works
- [ ] Baseline counts are saved in the repo
