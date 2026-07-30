# ☁️⚙️🔐 CloudGate

A lightweight CLI utility for managing AWS credentials (Console, EKS, KMS, and temporary S3 access), database uploads, and S3 lifecycle policies for IL2/IL4/IL5 environments.

---

## 📦 Installation

```bash
python3 install_cloudgate.py
```

| Installs cloudgate to ~/.local/bin and sets up environment loading in your shell.
| The .pyz bundle is stored at:
| ~/.cloudgate/cloudgate.pyz

## 🚀 Usage
### 🔐 Load AWS credentials via Bastion
Launch an interactive session to retrieve and assume credentials for your environment:
`cloudgate creds`

You will be prompted to choose an access type with a numbered menu:

[1] AWS Console Access

[2] EKS Access

[3] KMS Access

### ✅ Credentials are automatically saved and activated.
If expired or missing, other commands will display:
`❌ AWS credentials missing or expired. Please run 'cloudgate creds' first.`

After running cloudgate creds, a file named `current_creds.env` is created in `~/.cloudgate/`. The first time you run the script, a one-time setup configures your shell to automatically `source` this file every time a new terminal session is launched.
> **To activate the new credentials in your current terminal session, the script will provide a `source` command for you to run.**

### 📤 Upload a SQL dump to S3 (e.g., pg_dump file)
`cloudgate upload`
	-	Uploads a PostgreSQL/MySQL dump file to the appropriate S3 bucket.
	-	Requires valid credentials (cloudgate creds).

### ♻️ Set a lifecycle policy for a bucket
`cloudgate lifecycle`
	- The script will guide you through an interactive, numbered menu to select a bucket type (minio or pb-mdo).
	- It applies a Glacier lifecycle policy to the selected S3 bucket.
	- You can go back from a bucket list by entering 0.
	- If no buckets are found for a selected type, you can cancel the operation with 0 during minio or pb-mdo selection.
	- Prompts for a Jira ticket and automatically:
		-	Creates a Git branch
		-	Removes IRSA S3 Terraform resources
		-	Opens a Merge Request (MR) for review

### 🔑 Generate Temporary S3 Credentials
`cloudgate temp_s3`
	-	Loads temporary credentials for limited S3 access.

### ⬆️ Upgrade cloudgate to the latest version
`cloudgate upgrade`
	-	Downloads and replaces the installed version.
	-	Shows a ⚠️ warning when a newer version is available.

### ⚙️ Configuration File
cloudgate uses a configuration file at your home directory:
`~/.cloudgate/config.yaml`
#### Example:
```bash
version: 1.0.0
repos:
  pipeline-infrastructure:
    il2: /PlatformOne/PartyBus/il2/pipeline-infrastructure
    il4: /PlatformOne/PartyBus/il4/pipeline-infrastructure
    il5: /PlatformOne/PartyBus/il5/pipeline-infrastructure
```
### 🔐 GitLab Credentials for Merge Requests
For Merge Request (MR) creation with the command `cloudgate lifecycle`,  
you can reuse the same **GitLab access tokens used for Gearbox**.

Add these tokens to your cloudgate credentials file:
`~/.cloudgate/credentials`
#### Example:
```
gitlab:
  il2: <gearbox-il2-token>
  il4: <gearbox-il4-token>
  il5: <gearbox-il5-token>
```
##### 📌 Note:
- Tokens expire weekly and must be refreshed.
- Latest tokens are posted here: [PB MDO Alerts Channel](https://chat.il5.dso.mil/platform-one/channels/pb-mdo-alerts)

### 🛠 Requirements
	-	Python 3.8+
	-   boto3, requests, rich, and other required libraries are bundled
	-	A valid SSH key per environment (~/.ssh/il2_staging_rsa.pem, etc.)
	-	Required environment variables (used to infer AWS credentials):
	-	C1D_BASTION_IL2_IL4_STAGING, C1D_BASTION_IL2_IL4_PROD, C1D_BASTION_IL5_STAGING_PROD.

### 🧑‍💻 Developer Info
The source code is organized into modules for credential management, offboarding, and upgrades.  
Developers can browse the `cloudgate/` folder for CLI command implementations.

## ⬆️ Upgrade Process
Use:
```bash
cloudgate upgrade
```
This will:
	•	Download the latest .pyz release from the internal GitLab registry
	•	Use a self-contained script (updater.py) to safely replace your current version
	•	Verify the tool launches successfully afterward

🪛 If upgrade fails, run:
```bash
python3 install_cloudgate.py
```

## 🙋‍♂️ Help
To view all available commands and options `--help` is optional:
```bash
cloudgate
```
You can also get detailed help for any subcommand by running:

```bash
cloudgate creds --help
```
This will display usage details and options for that specific command, helping you understand how to use it effectively.

## 🔄 Uninstallation
To uninstall `cloudgate`, use the included uninstall script:
```bash
python3 uninstall_cloudgate.py
```
This will:
	-	Remove the cloudgate binary from ~/.local/bin
	-	Clean up config and cache directories (~/.config/cloudgate, ~/.cache/cloudgate)
	-	Remove old .shiv cache entries related to cloudgate
	-	Clean references from .bashrc, .zshrc, and .profile

For a **full purge** (also removes AWS credential/cache files like ~/.aws/credentials, ~/.aws/sso/cache, etc.):
```bash
python3 uninstall_cloudgate.py --full
```

## ✍️ Make a signed commit
>⚠️ **Note:** The commit message must begin with `release:` followed by the semantic version (e.g., 2.0.0). This should reflect whether it’s a **major**, **minor**, or **patch** update.
```bash
git commit -S -m "release: 3.3.1"
```
###	**Push directly to master** (required for CI release trigger and verification):
```bash
git push origin master
```

## 📝 License

This tool is developed and maintained for use by Platform One Mission Delivery Operations (PB MDO).

It is intended for internal use within approved environments and is not licensed for public distribution