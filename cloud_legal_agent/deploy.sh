#!/usr/bin/env bash
set -e

# ==============================================================================
# deploy.sh - Personal Legal Cloud Agent Deployment Script
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=== Personal Legal Cloud Agent Deployment Helper ==="
echo "Mode options:"
echo "  1) local   - Run locally using virtual environment"
echo "  2) test    - Run automated test suite"
echo "  3) bundle  - Package self-contained legal_bot_bundle.tar.gz for cloud"
echo "  4) vm      - Deploy to 24/7 GCP Always-Free e2-micro VM ($0/mo)"
echo "  5) docker  - Build and run self-contained Docker container locally"
echo "  6) cloud   - Deploy container to Google Cloud Run"
echo ""

MODE="${1:-local}"

case "$MODE" in
  local)
    echo "[INFO] Running Legal Advisor Discord Bot locally..."
    cd "$SCRIPT_DIR"
    if [ ! -d ".venv" ]; then
      echo "[SETUP] Creating virtual environment..."
      python3 -m venv .venv
      .venv/bin/pip install --upgrade pip
      .venv/bin/pip install -r requirements.txt
    fi
    exec .venv/bin/python bot.py
    ;;

  test)
    echo "[TEST] Running unit test suite..."
    cd "$SCRIPT_DIR"
    exec .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
    ;;

  bundle)
    exec bash "${SCRIPT_DIR}/deploy/bundle.sh"
    ;;

  vm)
    exec bash "${SCRIPT_DIR}/deploy/deploy_gcp_vm.sh"
    ;;

  docker)
    echo "[DOCKER] Building self-contained container image..."
    cd "$ROOT_DIR"
    docker build -t legal-advisor-bot:latest -f cloud_legal_agent/Dockerfile .
    echo "[DOCKER] Running container on port 8080..."
    docker run --rm -it \
      --env-file cloud_legal_agent/.env \
      -p 8080:8080 \
      legal-advisor-bot:latest
    ;;

  cloud)
    PROJECT_ID="${GCP_PROJECT:?Set GCP_PROJECT environment variable before deploying}"
    REGION="${GCP_REGION:-asia-south1}"
    IMAGE_NAME="gcr.io/${PROJECT_ID}/legal-advisor-bot:latest"

    echo "[CLOUD RUN] Building container for GCP Project: ${PROJECT_ID}..."
    cd "$ROOT_DIR"
    gcloud builds submit --tag "$IMAGE_NAME" -f cloud_legal_agent/Dockerfile .

    echo "[CLOUD RUN] Deploying service to Cloud Run (${REGION})..."
    gcloud run deploy legal-advisor-bot \
      --image "$IMAGE_NAME" \
      --platform managed \
      --region "$REGION" \
      --allow-unauthenticated \
      --memory 512Mi \
      --cpu 1 \
      --min-instances 1 \
      --set-env-vars ENV=production
    ;;

  *)
    echo "Unknown mode: $MODE"
    echo "Usage: ./deploy.sh [local|test|docker|cloud]"
    exit 1
    ;;
esac
