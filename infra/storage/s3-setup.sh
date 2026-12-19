#!/usr/bin/env bash
# s3-setup.sh: private, versioned, encrypted artifact bucket (issues #5 B-03, #11 CORE-03 · R5).
#
# Creates  tml-artifacts-<account-id> in us-east-1 with versioning, all four Block Public Access settings,
#          default encryption SSE-S3 (AES256), project tags, and a lifecycle rule that expires noncurrent
#          versions after 30 days and aborts incomplete multipart uploads after 1 day (cost control).
# Run in   CloudShell of the deployment account. Safe to re-run: every setting is re-applied.
# Output   the bucket name, also appended to ~/tml-ids.env as S3_BUCKET
# Exit     0 ready · 1 no AWS credentials
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1
OWNER=${OWNER:-Yasseen}
IDS_FILE=${IDS_FILE:-$HOME/tml-ids.env}

ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) \
  || { echo "No AWS credentials. Run this in CloudShell." >&2; exit 1; }
BUCKET=tml-artifacts-$ACCOUNT

if aws s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1; then
  echo "Bucket $BUCKET exists; re-applying its settings."
else
  aws s3api create-bucket --bucket "$BUCKET" >/dev/null     # us-east-1: no LocationConstraint
  echo "Created $BUCKET"
fi

aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$BUCKET" --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-bucket-tagging --bucket "$BUCKET" --tagging \
  "TagSet=[{Key=Project,Value=team-model-locker},{Key=Owner,Value=$OWNER},{Key=Name,Value=$BUCKET}]"
aws s3api put-bucket-lifecycle-configuration --bucket "$BUCKET" --lifecycle-configuration '{
  "Rules": [{
    "ID": "tml-cost-control", "Status": "Enabled", "Filter": {"Prefix": ""},
    "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
    "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1}
  }]}'
# CORS for the web dashboard: the browser PUTs the file straight to S3 with the presigned link and reads the
# x-amz-version-id header to commit that exact version. Only the project's sslip.io names, only PUT and GET.
aws s3api put-bucket-cors --bucket "$BUCKET" --cors-configuration '{
  "CORSRules": [{
    "AllowedOrigins": ["https://*.sslip.io"], "AllowedMethods": ["PUT", "GET"], "AllowedHeaders": ["*"],
    "ExposeHeaders": ["x-amz-version-id", "ETag"], "MaxAgeSeconds": 3000
  }]}'

grep -q '^S3_BUCKET=' "$IDS_FILE" 2>/dev/null || echo "S3_BUCKET=$BUCKET" >> "$IDS_FILE"

echo
echo "Versioning : $(aws s3api get-bucket-versioning --bucket "$BUCKET" --query Status --output text)"
echo "Encryption : $(aws s3api get-bucket-encryption --bucket "$BUCKET" \
  --query 'ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm' --output text)"
echo "Public     : $(aws s3api get-public-access-block --bucket "$BUCKET" \
  --query 'PublicAccessBlockConfiguration.[BlockPublicAcls,IgnorePublicAcls,BlockPublicPolicy,RestrictPublicBuckets]' --output text)"
echo "CORS       : $(aws s3api get-bucket-cors --bucket "$BUCKET" --query 'CORSRules[0].AllowedOrigins' --output text)"
echo
echo "S3_BUCKET=$BUCKET   <- put this in the EC2 .env"
