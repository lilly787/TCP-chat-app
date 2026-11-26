# Cloud Deployment Guide — AWS EC2 (Free Tier)

## Why AWS EC2?
EC2 provides a virtual Linux server accessible from anywhere on the internet. The `t2.micro` instance is **free tier eligible** (750 hours/month for 12 months), making it ideal for this assignment with zero cost risk.

**Estimated cost:** \$0.00 (within free tier) — \$0.012/hr if free tier is exhausted.

---

## Step 1: Create an AWS Account
1. Go to https://aws.amazon.com and click **Create a Free Account**
2. Enter payment details (required but not charged within free tier)
3. Set up billing alert: **Billing → Budgets → Create Budget → \$1 threshold**

---

## Step 2: Launch an EC2 Instance

1. Log in to **AWS Console** → search **EC2** → click **Launch Instance**
2. Configure:
   - **Name:** `tcp-chat-server`
   - **AMI:** Ubuntu Server 22.04 LTS (Free tier eligible)
   - **Instance type:** `t2.micro` (Free tier eligible)
   - **Key pair:** Create new → name it `chat-key` → download `chat-key.pem`
   - **Network settings:** Click **Edit**

3. **Security Group rules** (firewall):

   | Type | Protocol | Port | Source | Purpose |
   |------|----------|------|--------|---------|
   | SSH | TCP | 22 | My IP only | Remote access |
   | Custom TCP | TCP | 9999 | 0.0.0.0/0 | Chat server |

   > ⚠️ Port 22 must be **My IP only** — never 0.0.0.0/0 for SSH.

4. Click **Launch Instance**. Wait ~1 minute for it to start.
5. Note your **Public IPv4 address**: **`13.60.24.184`** (Instance ID: `i-04190e48c47581ac8`)

---

## Step 3: Connect to Your Instance

```powershell
# Windows PowerShell — fix key permissions first
icacls "C:\Users\Pc\Downloads\chat-key.pem" /inheritance:r /grant:r "$($env:USERNAME):(R)"

# SSH into the server
ssh -i "C:\Users\Pc\Downloads\chat-key.pem" ubuntu@13.60.24.184
```

---

## Step 4: Install Python and Upload Files

```bash
# On the EC2 instance:
sudo apt update && sudo apt install -y python3 python3-pip
mkdir ~/tcp-chat
```

```powershell
# Back on your Windows machine — upload the src files:
scp -i "C:\path\to\chat-key.pem" -r "C:\Users\Pc\Desktop\TCP_Chat_Project\src" ubuntu@54.123.45.67:~/tcp-chat/
```

---

## Step 5: Run the Server on EC2

```bash
# On EC2:
cd ~/tcp-chat/src

# Using environment variables (no hardcoded values):
export CHAT_HOST=0.0.0.0
export CHAT_PORT=9999

# Run in background so it stays up after you close SSH:
nohup python3 server.py --host $CHAT_HOST --port $CHAT_PORT > chat.log 2>&1 &
echo "Server PID: $!"
```

Verify it's running:
```bash
ps aux | grep server.py
netstat -tlnp | grep 9999
```

---

## Step 6: Connect from Your Local Machine

```powershell
# On your Windows machine:
cd C:\Users\Pc\Desktop\TCP_Chat_Project\src
python client.py --host 54.123.45.67 --port 9999 --username alice
```

Open another terminal for a second client:
```powershell
python client.py --host 54.123.45.67 --port 9999 --username bob
```

---

## Step 7: Stop the Server (Clean Shutdown)

```bash
# On EC2 — find and kill the server process:
pkill -f "python3 server.py"

# Or use the PID you saved:
kill <PID>
```

To **stop the EC2 instance** (avoids charges if free tier runs out):
- AWS Console → EC2 → Instances → Select instance → **Instance State → Stop**

---

## Security Notes

| Concern | Implementation |
|---------|---------------|
| No TLS | Raw TCP used (acceptable for academic demo; production would use TLS via `ssl` module) |
| Credentials | None hardcoded — uses environment variables |
| Ports exposed | Only 9999 (chat) and 22 (SSH from your IP only) |
| Secrets in git | `.gitignore` excludes `.env`, `*.pem`, `*.key` |

**TLS justification for report:** This deployment does not use TLS because it is an academic demonstration of transport-layer TCP concepts. Adding TLS (via Python's `ssl.wrap_socket()`) would encrypt the byte stream but would obscure the raw TCP framing that Wireshark captures need to show. In a production system, TLS would be mandatory.

---

## Cloud Architecture Diagram

```
Internet
   │
   ▼
┌──────────────────────────────────────────────────────┐
│  AWS Cloud (Region: us-east-1)                        │
│                                                        │
│  ┌──────────────────────────────────────────────────┐ │
│  │  VPC (Virtual Private Cloud)                      │ │
│  │                                                    │ │
│  │  ┌────────────────┐    Security Group             │ │
│  │  │  EC2 t2.micro  │    ┌──────────────────────┐  │ │
│  │  │  Ubuntu 22.04  │    │ Inbound Rules:        │  │ │
│  │  │                │    │ TCP 9999 ← 0.0.0.0/0  │  │ │
│  │  │  server.py     │    │ TCP 22   ← My IP only  │  │ │
│  │  │  port 9999     │    └──────────────────────┘  │ │
│  │  └────────────────┘                               │ │
│  │         ▲  Public IPv4: 54.x.x.x                  │ │
│  └─────────│────────────────────────────────────────┘ │
└────────────│──────────────────────────────────────────┘
             │  TCP port 9999
    ┌────────┴───────────────────┐
    │                             │
┌───▼──────┐              ┌───▼──────┐
│ Client A  │              │ Client B  │
│ alice     │              │ bob       │
│ (local PC)│              │ (local PC)│
└───────────┘              └───────────┘
```

---

## Restart / Recovery

```bash
# If server crashes, restart it:
cd ~/tcp-chat/src
nohup python3 server.py --host 0.0.0.0 --port 9999 > chat.log 2>&1 &

# View live logs:
tail -f chat.log

# Check if port is open:
ss -tlnp | grep 9999
```
