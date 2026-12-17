"""Settings, read from environment variables only. No credentials live in code."""
import os


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"environment variable {name} is required (see .env.example)")
    return value


DATABASE_URL: str = _required("DATABASE_URL")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info").upper()

# S3 (Workflow 1). No access keys: boto3 uses the EC2 instance profile, or ~/.aws/credentials locally.
AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET: str = os.getenv("S3_BUCKET", "")
# Local testing only (e.g. a moto server). Unset on EC2, where the real S3 endpoint is used.
S3_ENDPOINT_URL: str | None = os.getenv("S3_ENDPOINT_URL") or None
PRESIGN_EXPIRY_SECONDS: int = int(os.getenv("PRESIGN_EXPIRY_SECONDS", "900"))
MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))

# Demo users (APP-00). The plain tokens only live in .env; the database stores their SHA-256.
SEED_LEAD_TOKEN: str = os.getenv("SEED_LEAD_TOKEN", "")
SEED_MEMBER_TOKEN: str = os.getenv("SEED_MEMBER_TOKEN", "")
