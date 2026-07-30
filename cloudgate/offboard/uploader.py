import os
import subprocess
import sys


def upload_backup(bucket: str, app: str, file_path: str):
    """Upload application backup to S3."""

    try:
        if not os.path.isfile(file_path):
            print(f"❌ File not found: {file_path}")
            sys.exit(1)

        filename = os.path.basename(file_path)
        dest_key = f"{app}/{filename}"

        destination = f"s3://{bucket}/{dest_key}"

        print(f"📤 Uploading to {destination}...")

        subprocess.run(
            [
                "aws",
                "s3",
                "cp",
                file_path,
                destination,
            ],
            check=True,
        )

        print(f"✅ Backup uploaded to {destination}")

    except KeyboardInterrupt:
        print("\n⚠️ Upload cancelled by user.")
        sys.exit(1)

    except subprocess.CalledProcessError as e:
        print(f"❌ Upload failed: {e}")
        sys.exit(1)