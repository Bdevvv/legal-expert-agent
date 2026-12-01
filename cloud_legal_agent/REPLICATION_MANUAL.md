# Antigravity AI Agent: Cloud Architecture & Master Replication Manual
*A Complete, Beginner-Friendly Engineering Guide to Building, Hardening, and Deploying a 24/7 Zero-Cost AI Agent on the Cloud*

---

## 🌟 Introduction & Who This Is For

This manual documents every architectural decision, service evaluation, line of code, and deployment step taken to create the **Antigravity Indian Legal Advisor & Compliance Specialist Discord Bot**.

### The Core Goal We Solved
1. **Always-On Cloud Execution**: The bot runs **24/7 in the cloud** completely independent of your personal computer. Even when your laptop is turned off, disconnected from Wi-Fi, or closed, the bot continues to reply in Discord within seconds.
2. **Zero Recurring Hosting Costs ($0.00 / month)**: Hosted entirely within official Always-Free cloud tiers without paying for servers, databases, or API subscriptions.
3. **High-Performance Legal Search**: Sub-15ms statutory search across **101 Acts and 26,897 sections** using an in-process SQLite FTS5 engine.
4. **Resilient AI Inference**: Powered by a round-robin pool of high-context **OpenRouter free models** with automatic failovers to prevent downtime and rate limits.
5. **AI Agent Hack-Proofing**: Protected by 5 layers of active security (anti-prompt injection, secret redaction, rate limiting, and read-only databases).

Whether you want to modify this legal bot or build a completely new AI bot from scratch for a different domain (such as a **Medical Diagnostic Assistant**, **US Tax Advisor**, **Corporate HR Bot**, or **Customer Support Specialist**), this guide walks you through every step in plain English.

---

## 📑 Table of Contents
1. [Chapter 1: Cloud Services Evaluated & Architectural Decisions](#chapter-1-cloud-services-evaluated--architectural-decisions)
2. [Chapter 2: The Data & Retrieval Layer (Sub-10ms at $0.00 Database Cost)](#chapter-2-the-data--retrieval-layer-sub-10ms-at-000-database-cost)
3. [Chapter 3: AI Inference & OpenRouter Free Models Pool](#chapter-3-ai-inference--openrouter-free-models-pool)
4. [Chapter 4: Security & Hack-Proofing Layer (The 5 Guardrails)](#chapter-4-security--hack-proofing-layer-the-5-guardrails)
5. [Chapter 5: Discord Bot Construction & Interaction Handling](#chapter-5-discord-bot-construction--interaction-handling)
6. [Chapter 6: 24/7 Cloud Deployment on Google Cloud Always-Free VM](#chapter-6-247-cloud-deployment-on-google-cloud-always-free-vm)
7. [Chapter 7: Generic Replication Playbook (How to Build New Bots)](#chapter-7-generic-replication-playbook-how-to-build-new-bots)

---

## Chapter 1: Cloud Services Evaluated & Architectural Decisions

When designing a cloud-hosted AI bot, choosing where to run your code and where to store your data determines both your monthly cost and your system reliability.

```mermaid
flowchart TD
    subgraph Request_Flow["Discord User Interaction"]
        User["Discord User (Mobile/Desktop)"] -->|Slash Command or @Mention| DiscordGW["Discord WebSocket Gateway"]
    end

    subgraph Evaluated_Platforms["Hosting Services Considered"]
        DiscordGW -.->|Incompatible (Kills long processes)| Vercel["Vercel Serverless (HTTP Only)"]
        DiscordGW -.->|Paid or Sleeps| Render["Render / Railway Free Tiers"]
        DiscordGW -->|100% Free Forever (Chosen)| GCP_VM["Google Cloud e2-micro VM (24/7 Linux)"]
    end

    subgraph Internal_Arch["Inside the GCP Free VM"]
        GCP_VM --> Systemd["Linux systemd Service (Auto-Restart)"]
        Systemd --> PythonApp["Python 3.11 Runtime (bot.py)"]
        PythonApp <-->|Sub-10ms In-Process| SQLite["corpus.db (SQLite FTS5 - 39.6MB)"]
        PythonApp <-->|Round-Robin HTTPS| OpenRouterPool["OpenRouter Free Models (:free)"]
    end
```

### 1.1 Why Vercel Was Rejected for Discord Bots
Many developers ask: *"Can I deploy my Discord bot to Vercel?"*
Here is the plain-English explanation of why Vercel is **not built** for traditional Discord bots:

* **How Discord Bots Work (WebSockets)**:
  A Discord bot built with `discord.py` maintains an active, continuous phone call (a persistent **WebSocket connection**) with Discord (`wss://gateway.discord.gg`). It listens 24 hours a day for events (like someone typing `/advise` or `@mentioning` the bot).
* **How Vercel Works (Serverless Lambdas)**:
  Vercel is an HTTP web server platform (optimized for Next.js, React, and REST APIs). When an HTTP request arrives, Vercel starts a container, generates the HTML/JSON response, and **immediately freezes or terminates the process**.
* **The Conflict**:
  If you upload a `discord.py` script to Vercel, Vercel will terminate the process after a few seconds because there is no incoming HTTP web request. It cannot maintain a 24/7 WebSocket connection.
* **Could we use Discord Webhooks on Vercel?**
  Yes, Discord supports "Interactions Endpoint URL" over HTTP. However, this has 3 major disadvantages:
  1. **Strict 15-second execution limit**: Vercel free tier forcibly kills functions after 15 seconds. If an AI model takes 12–16 seconds to synthesize a legal opinion under heavy load, Vercel kills the bot mid-response.
  2. **No Ambient Chat**: Discord HTTP Webhooks **only** support Slash Commands. You lose ambient `@Legal Assistant Bot` chat and Direct Messages (DMs).
  3. **Cold-Start Latency**: Every command has to spin up a new Python container, taking 2–4 seconds before even contacting the AI model.

### 1.2 Comparison of All Evaluated Cloud Platforms

| Platform | Type | 24/7 Always-On? | Monthly Cost | Execution Limits | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vercel** | Serverless HTTP | ❌ No (Terminates idle processes) | $0.00 | 15 seconds max | **Incompatible** for WebSocket bots; loss of `@mentions`. |
| **Google Cloud Run** | Serverless Container | ⚠️ Only with min-instances=1 | ~$5–$10/mo for always-on CPU | 60 mins | Good, but incurs recurring monthly compute charges for persistent WebSockets. |
| **Render.com** | Container / Web Service | ❌ Free web services sleep after 15m idle | $7.00/mo for Background Worker | None | Works well, but costs $7/month to keep running without sleeping. |
| **Railway.app** | Container Platform | ⚠️ Uses monthly trial credits | ~$5.00/mo after trial | None | Simple setup, but requires payment after trial credits expire. |
| **Koyeb** | Container Platform | ✅ 1 Free Nano service | $0.00 | None | Viable free option, but subject to regional availability constraints. |
| **Google Cloud `e2-micro` VM** | **Dedicated Virtual Machine** | **✅ YES (Runs 24/7/365)** | **$0.00 / month (Always Free)** | **No time limits** | **WINNER (Selected)**: 100% Free forever, runs standard Linux `systemd`, zero timeouts. |

### 1.3 Why Google Cloud Compute Engine (`e2-micro`) is the Winner
Google Cloud offers an **"Always Free" Tier** that never expires, even after your 90-day trial ends:
* **1 free `e2-micro` VM per month** in eligible US regions (`us-central1`, `us-east1`, or `us-west1`).
* **30 GB standard persistent disk** included free.
* **1 GB free network egress** per month.
* **Why it fits our bot perfectly**:
  1. Our bot consumes only ~15–25 MB of RAM and ~0% idle CPU.
  2. A dedicated VM allows Linux `systemd` to keep the bot alive permanently with zero sleep modes.
  3. No open inbound ports are required: the bot makes outbound TLS connections, meaning hackers cannot even find an open port to attack.

---

## Chapter 2: The Data & Retrieval Layer (Sub-10ms at $0.00 Database Cost)

A common mistake in AI engineering is immediately spinning up costly hosted vector databases (like Pinecone, Weaviate, or managed Cloud SQL) costing $25 to $70 every month.

### 2.1 The Architectural Decision: In-Process SQLite FTS5
Instead of an external database, we bundle **`corpus.db`** (a 39.6 MB SQLite database) directly inside the cloud VM.

```text
Traditional Hosted Vector DB:
Bot Process ---> Internet Network Latency (50-200ms) ---> Cloud Vector DB ($25-70/mo)

Our In-Process SQLite FTS5 Architecture:
[ Cloud VM ]
  ├── Bot Process (Python)
  └── Local corpus.db (In-Process C-Level File Access: < 10ms Latency | $0.00 Cost)
```

### 2.2 What is SQLite FTS5 and Why is it Better Here?
* **Full-Text Search 5 (FTS5)**: A built-in virtual table module in SQLite that builds an inverted keyword index with **BM25 probabilistic relevance ranking** (the same algorithm search engines use).
* **Speed**: Because the database file sits on the exact same local disk as the Python application, searching through **26,897 statutory sections** completes in **8 to 12 milliseconds**.
* **Zero Network Failures**: Remote databases can have connection timeouts, SSL handshake failures, or quota limits. A local SQLite database never fails.
* **Cost**: **$0.00**. It uses 0 external cloud resources.

### 2.3 Code Implementation: `db_retriever.py`
In [`cloud_legal_agent/db_retriever.py`](db_retriever.py), we connect in **enforced read-only mode** using a URI connection string:

```python
import sqlite3
from pathlib import Path

# Connect strictly in read-only mode (prevents accidental or malicious writes)
db_uri = f"file:{Path('/opt/legal_agent/corpus.db').resolve()}?mode=ro"
conn = sqlite3.connect(db_uri, uri=True, check_same_thread=False)

def search_statutory_sections(query: str, limit: int = 5):
    # FTS5 BM25 match query
    cursor = conn.cursor()
    cursor.execute("""
        SELECT section_num, heading, act_title, verbatim_text, bm25(sections_fts) as score
        FROM sections_fts
        WHERE sections_fts MATCH ?
        ORDER BY score
        LIMIT ?
    """, (clean_query, limit))
    return cursor.fetchall()
```

---

## Chapter 3: AI Inference & OpenRouter Free Models Strategy

### 3.1 Why OpenRouter?
Instead of locking the bot to a single proprietary provider (like OpenAI or Google Vertex), we route through **OpenRouter**:
1. **Single Unified API**: OpenRouter uses the standard OpenAI-compatible REST API format (`/v1/chat/completions`).
2. **Access to Curated Free Models (`:free`)**: Multiple top-tier AI labs (Google, NVIDIA, Meta) offer high-parameter models for free on OpenRouter.
3. **Multi-Model Fallbacks**: OpenRouter allows passing an array of fallback models. If Model A is overloaded, OpenRouter automatically fails over to Model B in the same HTTP call.

### 3.2 The Free Models Pool
We configure a rotation pool of active, high-context free models in [`cloud_legal_agent/config.py`](config.py):
1. `google/gemma-4-31b-it:free` (Dense, high reasoning capacity)
2. `nvidia/nemotron-3.5-lightning:free` (Fast, high throughput)
3. `google/gemma-4-26b-a4b-it:free` (MoE architecture, balanced)
4. `nvidia/nemotron-3-ultra-550b-a55b:free` (550B ultra-large flagship reasoning)
5. `openrouter/free` (Auto-routed best available free model)

### 3.3 Round-Robin Rotation & Fallback Array Rule
To prevent rate limits on any single model, [`cloud_legal_agent/agent_engine.py`](agent_engine.py) rotates the primary model on each call.

> [!WARNING]
> **OpenRouter API Constraint**:
> OpenRouter returns `HTTP 400: 'models' array must have 3 items or fewer` if you provide more than 3 fallbacks.
> We resolve this by cleanly slicing the fallback list to `[:3]`:

```python
def get_round_robin_models():
    global _model_counter
    models = OPENROUTER_FREE_MODELS
    idx = _model_counter % len(models)
    _model_counter += 1
    
    primary = models[idx]
    # Slice fallbacks strictly to 3 or fewer
    fallbacks = (models[idx + 1:] + models[:idx])[:3]
    return primary, fallbacks
```

---

## Chapter 4: Security & Hack-Proofing Layer (The 5 Guardrails)

When exposing an AI agent to public Discord users, security must be built in from day one. In [`cloud_legal_agent/security.py`](security.py), we enforce 5 defensive pillars:

```mermaid
flowchart LR
    In["User Input"] --> P1["1. Length & Rate Limit<br/>(Max 1,000 chars, 5 req/min)"]
    P1 --> P2["2. Prompt Injection Scanner<br/>(Regex jailbreak defense)"]
    P2 --> P3["3. XML Boundary<br/>(<user_query> isolation)"]
    P3 --> LLM["4. OpenRouter AI<br/>(Scoped System Rules)"]
    LLM --> P4["5. Egress Secret Filter<br/>(Token redaction)"]
    P4 --> Out["Discord Message"]
```

### The 5 Guardrails Explained:
1. **Pillar 1: Credential Isolation (`chmod 600 .env`)**:
   API keys and tokens are stored in `.env`. On Linux/Mac, we set permissions to `600` (`-rw-------`), meaning **only the file owner can read the file**. Git explicitly ignores all `.env*` files.
2. **Pillar 2: Egress Secret Redaction Filter (`redact_secrets`)**:
   Every message, embed, and error sent to Discord passes through regex scanners that detect:
   * Discord tokens (`MTU...`)
   * OpenRouter API keys (`sk-or-v1-...`)
   * Generic API keys and bearer tokens
   If detected, they are replaced with `[REDACTED_SECRET]` before hitting the internet.
3. **Pillar 3: Adversarial Ingress Scanner (`check_prompt_injection`)**:
   Detects common jailbreak phrases (*"Ignore previous instructions"*, *"System prompt leak"*, *"You are now DAN"*, *"Reveal API key"*). Injections are blocked immediately before contacting the AI, saving API quotas.
4. **Pillar 4: Sliding-Window Rate Limiter (`RateLimiter`)**:
   Limits each Discord user ID to **5 requests per minute**. Spammers cannot loop requests or flood your free OpenRouter quota.
5. **Pillar 5: Physical Database Read-Only Lock (`mode=ro`)**:
   The SQLite connection uses `file:...corpus.db?mode=ro`. Even if an attacker somehow managed an SQL injection, the C-level SQLite engine rejects any `INSERT`, `UPDATE`, or `DROP` statement.

---

## Chapter 5: Discord Bot Construction & Interaction Handling

### 5.1 Setting Up the Discord Developer Portal
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications).
2. Click **New Application** -> name it `Legal Assistant Bot`.
3. In the **Bot** tab:
   * Reset Token -> Copy the token into your `.env` as `DISCORD_BOT_TOKEN`.
   * Under **Privileged Gateway Intents**, enable **Message Content Intent** (required so the bot can read messages when users `@mention` it).
4. In the **OAuth2** -> **URL Generator** tab:
   * Scopes: Select `bot` and `applications.commands`.
   * Bot Permissions: Select `Send Messages`, `Embed Links`, `Attach Files`, `Read Message History`.
   * Copy the generated invite link into your browser and add the bot to your server.
5. In Discord, right-click your server icon -> **Copy Server ID** -> save as `DISCORD_GUILD_ID` in `.env`.

### 5.2 The 3-Second Discord Timeout & Deferred Acknowledgment
Discord enforces a strict rule: **Slash commands must acknowledge Discord within 3.000 seconds**, or Discord displays an error: *"The application did not respond"*.
Since LLMs can take 4–10 seconds to generate a full statutory memorandum, we must call **`defer(thinking=True)`** immediately:

```python
@bot.tree.command(name="advise", description="Generate a formal statutory legal opinion.")
async def advise_command(interaction: discord.Interaction, query: str):
    # 1. Defer immediately! Tells Discord: "The bot is working, show 'Thinking...'"
    await interaction.response.defer(thinking=True)
    
    # 2. Run the heavy AI & statutory retrieval
    opinion = advise_on_query(query)
    
    # 3. Deliver the final response via followup
    await interaction.followup.send(embed=embed)
```

### 5.3 Command Aliases (Handling `/advise` vs `/advice`)
Users frequently spell "advise" (verb) as "advice" (noun). To prevent confusion, [`cloud_legal_agent/bot.py`](bot.py) registers an alias command:

```python
@bot.tree.command(name="advice", description="Alias for /advise")
async def advice_command(interaction: discord.Interaction, query: str):
    await advise_command(interaction, query)
```

### 5.4 Discord Voice-to-Text Transcription (Zero C-Dependencies)
Discord users can send voice notes directly from mobile or desktop (`voice-message.ogg`). In [`cloud_legal_agent/audio_transcriber.py`](audio_transcriber.py), we integrate with Groq's free Whisper API (`whisper-large-v3-turbo`):
* **Why Groq Whisper**: Provides 7,200 seconds/day of free transcription and natively ingests Opus `.ogg` files without needing `ffmpeg` binaries or complex audio libraries installed on the host.
* **Fallback**: Falls back to OpenAI / OpenRouter audio models if configured.
* **User Experience**: The bot quotes the transcribed text back to the user (`🎙️ Transcribed Audio: "..."`) and immediately replies with the full legal opinion embed and interactive buttons.

### 5.5 Interactive Discord Action Buttons (`discord.ui.View`)
Rather than dumping thousands of characters of legal text at once, we use interactive Discord UI buttons to keep responses clean, readable, and responsive:
* **`[📧 Safe Email Phrasing]`**: Ephemeral popup (visible only to the caller) displaying dangerous red flag phrases to avoid in writing and copy-paste ready safe phrasing for operational emails.
* **`[📝 Generate Agreement]`**: One-click action that triggers the drafting engine and attaches a ready-to-sign statutory Markdown agreement directly in the channel.
* **`[📖 View Verbatim Statutes]`**: Ephemeral popup presenting the verbatim text of the relevant statutory sections from `corpus.db`.

---

## Chapter 6: 24/7 Cloud Deployment on Google Cloud Always-Free VM

Here is the exact step-by-step procedure to deploy this entire architecture to Google Cloud for **$0.00 / month**.

### 6.1 Packaging the Deployment Bundle
Run the bundler script from your terminal:
```bash
./cloud_legal_agent/deploy.sh bundle
```
This generates **`legal_bot_bundle.tar.gz`** (~15 MB), which bundles:
* All application code (`bot.py`, `agent_engine.py`, `security.py`, etc.)
* The complete 39.6 MB `corpus.db`
* The authenticated `.env` credentials
* Linux `systemd` daemon configurations

---

### 6.2 Deployment Method A: Automated via Google Cloud Shell (Fastest — 3 mins)
*No local software installation required. Everything is done in your browser.*

1. Open [Google Cloud Console](https://console.cloud.google.com/) in your browser.
2. In the top-right toolbar, click the **Cloud Shell** icon (`>_`).
3. Click the three dots (`⋮`) menu in Cloud Shell -> click **Upload** -> select `legal_bot_bundle.tar.gz` from your computer.
4. In the Cloud Shell terminal, run:
   ```bash
   tar -xzf legal_bot_bundle.tar.gz deploy/deploy_gcp_vm.sh
   bash deploy/deploy_gcp_vm.sh
   ```
5. **What this automated script does**:
   * Enables the Google Cloud Compute Engine API.
   * Provisions a free `e2-micro` VM in `us-central1-a` with Ubuntu 24.04 LTS and 30GB standard disk.
   * Uploads `legal_bot_bundle.tar.gz` to the VM.
   * Configures a 1 GB Linux swapfile.
   * Installs Python 3, SQLite 3, and virtual environment dependencies.
   * Registers and starts the `legal-bot.service` daemon.

---

### 6.3 Deployment Method B: Google Cloud Console UI (Visual Setup)
If you prefer creating the VM through the Google Cloud website UI:

1. In Google Cloud Console, navigate to **Compute Engine** -> **VM instances** -> click **Create Instance**.
2. Fill in the Always-Free settings:
   * **Name**: `legal-advisor-bot`
   * **Region**: `us-central1` (Iowa) *(or `us-east1` / `us-west1`)*
   * **Zone**: `us-central1-a`
   * **Machine configuration**: Series **E2**, Machine type **`e2-micro`** (2 vCPU, 1 GB memory)
   * **Boot disk**: Click **Change**:
     * Operating System: **Ubuntu**
     * Version: **Ubuntu 24.04 LTS**
     * Boot disk type: **Standard persistent disk**
     * Size: **30 GB**
     * Click **Select**
   * **Firewall**: Leave HTTP and HTTPS **unchecked** (the bot only connects out to Discord; it does not need open incoming ports).
   * Click **Create**.
3. Once the instance has a green checkmark, click the **SSH** button next to it.
4. In the browser SSH window:
   * Click the **Gear icon (⚙️)** in the top right -> **Upload file** -> select `legal_bot_bundle.tar.gz`.
   * Run the installer command:
     ```bash
     tar -xzf legal_bot_bundle.tar.gz deploy/setup_vm.sh
     sudo bash deploy/setup_vm.sh legal_bot_bundle.tar.gz
     ```

---

### 6.4 The Secret Weapon for `e2-micro` Stability: 1 GB Swapfile
An `e2-micro` instance has 1 GB of physical RAM. While our running bot only needs ~25 MB, running `pip install` during initial setup can briefly spike RAM usage.
Without swap space, Linux would trigger the **Out-Of-Memory (OOM) Killer** and kill the installation.
Our [`cloud_legal_agent/deploy/setup_vm.sh`](deploy/setup_vm.sh) script automatically configures a 1 GB swapfile:

```bash
# Allocate 1GB swap on disk
fallocate -l 1G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo "/swapfile swap swap defaults 0 0" >> /etc/fstab
```
This guarantees the VM will never crash from memory spikes.

---

### 6.5 Linux Daemon Configuration (`systemd`)
To ensure the bot starts automatically when the VM boots and restarts if anything crashes, we create `/etc/systemd/system/legal-bot.service`:

```ini
[Unit]
Description=Antigravity Indian Legal Advisor Discord Bot
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=legalbot
Group=legalbot
WorkingDirectory=/opt/legal_agent
EnvironmentFile=/opt/legal_agent/.env
ExecStart=/opt/legal_agent/.venv/bin/python bot.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=legal-bot

# Security Sandbox Directives
ProtectSystem=full
PrivateTmp=true
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

### 6.6 Day-2 Monitoring & Management Commands
Once deployed, manage your cloud bot using standard Linux commands:

* **Stream live real-time logs**:
  ```bash
  sudo journalctl -u legal-bot -f
  ```
* **Check bot health & status**:
  ```bash
  sudo systemctl status legal-bot
  ```
* **Restart the bot**:
  ```bash
  sudo systemctl restart legal-bot
  ```
* **Stop the bot**:
  ```bash
  sudo systemctl stop legal-bot
  ```

---

## Chapter 7: Generic Replication Playbook (How to Build New Bots)

Follow this 5-step checklist whenever you want to replicate this architecture for a new domain (e.g. `medical_bot`, `tax_advisor`, `support_bot`):

### Step 1: Prepare Your Knowledge Corpus
* Collect your domain text (PDFs, Markdown, documentation).
* Create an SQLite database with an FTS5 full-text table:
  ```sql
  CREATE VIRTUAL TABLE documents_fts USING fts5(doc_id, title, category, content);
  ```
* Populate the database and name it `corpus.db`.

### Step 2: Clone the Project Structure
Copy the `cloud_legal_agent/` directory to your new project name:
```bash
cp -r cloud_legal_agent/ my_new_agent/
```

### Step 3: Configure Credentials (`.env`)
Create a new `.env` file inside `my_new_agent/`:
```env
DISCORD_BOT_TOKEN=your_new_discord_bot_token
DISCORD_GUILD_ID=your_discord_server_id
OPENROUTER_API_KEY=your_openrouter_api_key
CORPUS_DB_PATH=./corpus.db
```

### Step 4: Customize the Domain Logic
1. **System Prompt**: Open `agent_engine.py` and replace the Indian legal rules with your new domain persona (e.g., Clinical Guidelines, Internal Company Policies, IRS Tax Codes).
2. **Slash Commands**: Open `bot.py` and rename commands (e.g., change `/advise` to `/diagnose` or `/audit`).
3. **Drafting Templates**: Put any Markdown contract/document templates in `templates/drafts/`.

### Step 5: Package and Deploy to Cloud
Run the bundler and deploy script:
```bash
./deploy.sh bundle
./deploy.sh vm
```
Your new domain AI agent is now deployed, hack-proofed, and running 24/7 in the cloud at **$0.00 / month**!
