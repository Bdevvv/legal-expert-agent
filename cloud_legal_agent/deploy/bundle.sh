#!/usr/bin/env bash
# ==============================================================================
# bundle.sh - Package Legal Advisor Cloud Agent for VM Deployment
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_DIR="$(dirname "$SCRIPT_DIR")"
ROOT_DIR="$(dirname "$AGENT_DIR")"

BUNDLE_NAME="legal_bot_bundle.tar.gz"
OUTPUT_PATH="${ROOT_DIR}/${BUNDLE_NAME}"
STAGING_DIR="${AGENT_DIR}/_bundle_staging"

echo "=== Packaging Antigravity Legal Advisor Cloud Agent ==="
echo "[1/4] Preparing clean staging environment..."
rm -rf "${STAGING_DIR}"
mkdir -p "${STAGING_DIR}/deploy" "${STAGING_DIR}/templates"

# Verify corpus.db exists
if [ -f "${AGENT_DIR}/corpus.db" ]; then
  CORPUS_SRC="${AGENT_DIR}/corpus.db"
elif [ -f "${ROOT_DIR}/corpus.db" ]; then
  CORPUS_SRC="${ROOT_DIR}/corpus.db"
else
  echo "[-] Error: corpus.db not found!"
  exit 1
fi

echo "[2/4] Copying code, templates, and corpus database..."
cp "${AGENT_DIR}/"*.py "${STAGING_DIR}/"
cp "${AGENT_DIR}/requirements.txt" "${STAGING_DIR}/"
cp -r "${AGENT_DIR}/templates/"* "${STAGING_DIR}/templates/"
cp "${SCRIPT_DIR}/legal-bot.service" "${STAGING_DIR}/deploy/"
cp "${SCRIPT_DIR}/setup_vm.sh" "${STAGING_DIR}/deploy/"
cp "${CORPUS_SRC}" "${STAGING_DIR}/corpus.db"

# Copy credentials if present
if [ -f "${AGENT_DIR}/.env" ]; then
  echo "      Including authenticated .env configuration..."
  cp "${AGENT_DIR}/.env" "${STAGING_DIR}/.env"
  chmod 600 "${STAGING_DIR}/.env"
fi

echo "[3/4] Compressing into ${BUNDLE_NAME}..."
tar -czf "${OUTPUT_PATH}" -C "${STAGING_DIR}" .
rm -rf "${STAGING_DIR}"

BUNDLE_SIZE="$(du -h "${OUTPUT_PATH}" | awk '{print $1}')"
echo "[4/4] Package created successfully!"
echo "      Artifact:  ${OUTPUT_PATH}"
echo "      Size:      ${BUNDLE_SIZE}"
echo "======================================================================"
