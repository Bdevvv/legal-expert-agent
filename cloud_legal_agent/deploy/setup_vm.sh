#!/usr/bin/env bash
# ==============================================================================
# setup_vm.sh - Bootstrap and Daemonize Legal Advisor Bot on GCP Ubuntu/Debian VM
# ==============================================================================
set -euo pipefail

# Ensure running with root privileges
if [ "$EUID" -ne 0 ]; then
  echo "[-] Please run as root (or use sudo bash setup_vm.sh)"
  exit 1
fi

echo "======================================================================"
echo "  Deploying Antigravity Indian Legal Advisor Bot to 24/7 Cloud VM"
echo "======================================================================"

INSTALL_DIR="/opt/legal_agent"
BUNDLE_FILE="${1:-legal_bot_bundle.tar.gz}"

# 1. Allocate 1GB Swap (Vital for e2-micro stability)
if ! swapon --show | grep -q "/swapfile"; then
  echo "[1/7] Configuring 1 GB Linux swapfile for memory protection..."
  fallocate -l 1G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=1024
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  if ! grep -q "/swapfile" /etc/fstab; then
    echo "/swapfile swap swap defaults 0 0" >> /etc/fstab
  fi
  echo "      ✅ Swapfile active: $(free -h | awk '/Swap/ {print $2}')"
else
  echo "[1/7] ✅ Swapfile already configured."
fi

# 2. Install OS Dependencies
echo "[2/7] Installing base OS packages (python3, venv, sqlite3)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y -qq
apt-get install -y -qq python3 python3-venv python3-pip sqlite3 ca-certificates curl tar

# 3. Create Dedicated System User
echo "[3/7] Setting up dedicated system user 'legalbot'..."
if ! id -u legalbot >/dev/null 2>&1; then
  useradd -r -s /bin/false legalbot
fi

# 4. Extract Application Bundle
echo "[4/7] Deploying application files to ${INSTALL_DIR}..."
mkdir -p "${INSTALL_DIR}"

if [ -f "${BUNDLE_FILE}" ]; then
  tar -xzf "${BUNDLE_FILE}" -C "${INSTALL_DIR}"
elif [ -f "./${BUNDLE_FILE}" ]; then
  tar -xzf "./${BUNDLE_FILE}" -C "${INSTALL_DIR}"
elif [ -f "/tmp/${BUNDLE_FILE}" ]; then
  tar -xzf "/tmp/${BUNDLE_FILE}" -C "${INSTALL_DIR}"
else
  echo "[-] Error: Bundle file '${BUNDLE_FILE}' not found in current directory or /tmp."
  exit 1
fi

# Ensure .env is present with restricted permissions
if [ ! -f "${INSTALL_DIR}/.env" ]; then
  if [ -f "./.env" ]; then
    cp ./.env "${INSTALL_DIR}/.env"
  elif [ -f "/tmp/.env" ]; then
    cp /tmp/.env "${INSTALL_DIR}/.env"
  else
    echo "[-] Warning: No .env found. Please create ${INSTALL_DIR}/.env with credentials."
  fi
fi
if [ -f "${INSTALL_DIR}/.env" ]; then
  chmod 600 "${INSTALL_DIR}/.env"
fi

# 5. Create Python Virtual Environment & Install Dependencies
echo "[5/7] Creating Python virtual environment and installing dependencies..."
cd "${INSTALL_DIR}"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
./.venv/bin/pip install --upgrade pip --quiet
./.venv/bin/pip install -r requirements.txt --quiet

# 6. Set Directory Permissions
echo "[6/7] Securing permissions for user 'legalbot'..."
chown -R legalbot:legalbot "${INSTALL_DIR}"

# 7. Install and Enable Systemd Service
echo "[7/7] Installing systemd daemon (/etc/systemd/system/legal-bot.service)..."
if [ -f "${INSTALL_DIR}/deploy/legal-bot.service" ]; then
  cp "${INSTALL_DIR}/deploy/legal-bot.service" /etc/systemd/system/legal-bot.service
elif [ -f "./legal-bot.service" ]; then
  cp ./legal-bot.service /etc/systemd/system/legal-bot.service
elif [ -f "./deploy/legal-bot.service" ]; then
  cp ./deploy/legal-bot.service /etc/systemd/system/legal-bot.service
fi

systemctl daemon-reload
systemctl enable legal-bot.service
systemctl restart legal-bot.service

echo ""
echo "======================================================================"
echo "  Verifying Service Status..."
echo "======================================================================"
sleep 3

if systemctl is-active --quiet legal-bot.service; then
  echo "  ✅ SUCCESS: legal-bot.service is ACTIVE and RUNNING 24/7!"
  echo "  The bot is connected to Discord Gateway and listening for commands."
  echo ""
  echo "  Useful Commands:"
  echo "    - View Live Logs:  sudo journalctl -u legal-bot -f"
  echo "    - Restart Bot:     sudo systemctl restart legal-bot"
  echo "    - Stop Bot:        sudo systemctl stop legal-bot"
else
  echo "  ❌ ERROR: legal-bot.service failed to start. Recent logs:"
  journalctl -u legal-bot -n 25 --no-pager
  exit 1
fi
echo "======================================================================"
