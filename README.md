# ☁️⚙️🔐 CloudGate

A lightweight CLI utility for managing cloud credentials (Console, Kubernetes, KMS, and temporary object storage access), database uploads, and object storage lifecycle policies.

## 📦 Installation

```bash
python3 install_cloudgate.py
```

Installs CloudGate to:

```bash
~/.local/bin
```

The `.pyz` bundle is stored at:

```bash
~/.cloudgate/cloudgate.pyz
```

## 🚀 Usage

### 🔐 Load Cloud Credentials via Bastion

Launch an interactive session to retrieve and assume credentials:

```bash
cloudgate creds
```

Select an access type:

```text
[1] Console Access
[2] Kubernetes Access
[3] KMS Access
```

Credentials are automatically saved and activated.

If credentials are missing or expired:

```text
❌ Credentials missing or expired. Please run 'cloudgate creds' first.
```

After running `cloudgate creds`, the following file is created:

```bash
~/.cloudgate/current_creds.env
```

The first execution configures your shell to automatically source this file when a new terminal session starts.

To activate credentials in the current terminal session, run the `source` command provided by CloudGate.

## 📤 Upload Database Dump

```bash
cloudgate upload
```

Uploads PostgreSQL/MySQL dump files to the configured object storage bucket.

Requires valid credentials:

```bash
cloudgate creds
```

## ♻️ Configure Object Storage Lifecycle Policy

```bash
cloudgate lifecycle
```

Features:

* Interactive bucket selection menu.
* Applies lifecycle retention policies.
* Enter `0` to return to previous menus or cancel.
* Prompts for a tracking ticket.
* Automatically:

  * Creates a Git branch.
  * Removes obsolete storage identity resources.
  * Opens a Merge Request for review.

## 🔑 Generate Temporary Object Storage Credentials

```bash
cloudgate temp_s3
```

Loads temporary credentials for limited object storage access.

## ⬆️ Upgrade CloudGate

```bash
cloudgate upgrade
```

Features:

* Downloads the latest release.
* Replaces the installed version.
* Displays a warning when updates are available.

## ⚙️ Configuration File

CloudGate configuration:

```bash
~/.cloudgate/config.yaml
```

Example:

```yaml
version: 1.0.0

repos:
  infrastructure:
    environment1: /path/to/environment1/infrastructure
    environment2: /path/to/environment2/infrastructure
    environment3: /path/to/environment3/infrastructure
```

## 🔐 Git Credentials for Merge Requests

Merge Request creation requires Git access tokens.

Add tokens to:

```bash
~/.cloudgate/credentials
```

Example:

```yaml
git:
  environment1: <access-token>
  environment2: <access-token>
  environment3: <access-token>
```

Notes:

* Tokens expire periodically and must be refreshed.
* Follow your organization's approved token management process.

## 🛠 Requirements

* Python 3.8+
* Bundled dependencies:

  * `boto3`
  * `requests`
  * `rich`
  * Additional required libraries

SSH keys:

```bash
~/.ssh/environment_key.pem
```

Required environment variables:

```bash
BASTION_ENVIRONMENT_1
BASTION_ENVIRONMENT_2
BASTION_ENVIRONMENT_3
```

## 🧑‍💻 Developer Information

Source code modules include:

* Credential management.
* Lifecycle automation.
* Repository operations.
* Upgrade functionality.

CLI implementations are located in:

```bash
cloudgate/
```

## ⬆️ Upgrade Process

Run:

```bash
cloudgate upgrade
```

The upgrade process:

* Downloads the latest `.pyz` release.
* Runs the self-contained updater.
* Replaces the current installation.
* Validates the installation.

If upgrade fails:

```bash
python3 install_cloudgate.py
```

## 🙋‍♂️ Help

Show available commands:

```bash
cloudgate
```

Command-specific help:

```bash
cloudgate creds --help
```

## 🔄 Uninstallation

Run:

```bash
python3 uninstall_cloudgate.py
```

Removes:

* CloudGate binary.
* Configuration files.
* Cache directories.
* Package cache entries.
* Shell initialization references.

Full cleanup:

```bash
python3 uninstall_cloudgate.py --full
```

## ✍️ Signed Release Commit

Release commits must begin with `release:` followed by the semantic version.

Example:

```bash
git commit -S -m "release: 1.0.0"
```

## 🚀 Release Push

Push to the release branch:

```bash
git push origin master
```

## 📝 License

CloudGate is developed and maintained for internal organizational use.

It is intended for approved environments and is not licensed for public distribution.
