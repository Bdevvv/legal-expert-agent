#!/usr/bin/env bash
# ==============================================================================
# deploy_gcp_vm.sh - 1-Click GCP Always-Free e2-micro VM Deployer
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_DIR="$(dirname "$SCRIPT_DIR")"
ROOT_DIR="$(dirname "$AGENT_DIR")"

PROJECT_ID="${GCP_PROJECT:?Set GCP_PROJECT environment variable before deploying}"
ZONE="${GCP_ZONE:-us-central1-a}"
REGION="${ZONE%-*}"
INSTANCE_NAME="${GCP_INSTANCE_NAME:-legal-advisor-bot}"
BUNDLE_PATH="${ROOT_DIR}/legal_bot_bundle.tar.gz"

echo "======================================================================"
echo "  Deploying Legal Advisor Bot to GCP Always-Free e2-micro Instance"
echo "======================================================================"
echo "Project ID:      ${PROJECT_ID}"
echo "Target Zone:     ${ZONE} (${REGION} - Always-Free Eligible)"
echo "VM Instance:     ${INSTANCE_NAME} (e2-micro, 30GB pd-standard)"
echo "Monthly Cost:    \$0.00 / month (100% Free Forever)"
echo "======================================================================"

# Check if gcloud is installed
if ! command -v gcloud &>/dev/null; then
  echo "[-] Error: 'gcloud' CLI is not installed or not in PATH."
  echo "    You can run this script directly inside Google Cloud Shell (shell.cloud.google.com)!"
  exit 1
fi

# Set project
gcloud config set project "${PROJECT_ID}" --quiet

# 1. Ensure Compute Engine API is enabled
echo "[1/5] Checking Compute Engine API..."
gcloud services enable compute.googleapis.com --project="${PROJECT_ID}" --quiet

# 2. Ensure bundle exists, create if missing
if [ ! -f "${BUNDLE_PATH}" ]; then
  echo "[2/5] Creating deployment bundle..."
  bash "${SCRIPT_DIR}/bundle.sh"
else
  echo "[2/5] Deployment bundle verified: $(du -h "${BUNDLE_PATH}" | awk '{print $1}')"
fi

# 3. Create e2-micro VM if not exists
echo "[3/5] Checking VM instance '${INSTANCE_NAME}' in ${ZONE}..."
if ! gcloud compute instances describe "${INSTANCE_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" &>/dev/null; then
  echo "      Provisioning Always-Free e2-micro instance..."
  gcloud compute instances create "${INSTANCE_NAME}" \
    --project="${PROJECT_ID}" \
    --zone="${ZONE}" \
    --machine-type="e2-micro" \
    --network-interface="network-tier=STANDARD" \
    --image-family="ubuntu-2404-lts" \
    --image-project="ubuntu-os-cloud" \
    --boot-disk-size="30GB" \
    --boot-disk-type="pd-standard" \
    --boot-disk-device-name="${INSTANCE_NAME}-disk" \
    --tags="legal-bot" \
    --metadata="enable-oslogin=TRUE" \
    --quiet
  echo "      ✅ Instance created. Waiting for boot..."
  sleep 20
else
  echo "      ✅ Instance '${INSTANCE_NAME}' already exists."
fi

# 4. Upload deployment bundle to VM
echo "[4/5] Uploading legal_bot_bundle.tar.gz to ${INSTANCE_NAME}..."
# Retry loop for SSH readiness
MAX_RETRIES=6
RETRY_COUNT=0
until gcloud compute scp "${BUNDLE_PATH}" "${INSTANCE_NAME}:/tmp/legal_bot_bundle.tar.gz" --zone="${ZONE}" --project="${PROJECT_ID}" --quiet; do
  RETRY_COUNT=$((RETRY_COUNT+1))
  if [ $RETRY_COUNT -ge $MAX_RETRIES ]; then
    echo "[-] Failed to scp to instance after multiple attempts."
    exit 1
  fi
  echo "      Waiting for SSH service to become ready... (Attempt ${RETRY_COUNT}/${MAX_RETRIES})"
  sleep 10
done

# 5. Execute setup_vm.sh remotely
echo "[5/5] Bootstrapping bot environment and starting systemd service..."
gcloud compute ssh "${INSTANCE_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" --command="
  sudo tar -xzf /tmp/legal_bot_bundle.tar.gz -C /tmp deploy/setup_vm.sh
  sudo bash /tmp/deploy/setup_vm.sh /tmp/legal_bot_bundle.tar.gz
" --quiet

echo ""
echo "======================================================================"
echo "  🎉 DEPLOYMENT COMPLETE! YOUR BOT IS NOW RUNNING 24/7 IN THE CLOUD!"
echo "======================================================================"
echo "  Instance:   ${INSTANCE_NAME} (${ZONE})"
echo "  Cost:       \$0.00 / month (Google Cloud Always-Free Tier)"
echo "  Status:     Online on Discord Gateway 24/7"
echo ""
echo "  Live Monitoring Commands:"
echo "    - Stream Live Bot Logs:"
echo "      gcloud compute ssh ${INSTANCE_NAME} --zone=${ZONE} --command='sudo journalctl -u legal-bot -f'"
echo "    - Check Service Status:"
echo "      gcloud compute ssh ${INSTANCE_NAME} --zone=${ZONE} --command='sudo systemctl status legal-bot'"
echo "======================================================================"
