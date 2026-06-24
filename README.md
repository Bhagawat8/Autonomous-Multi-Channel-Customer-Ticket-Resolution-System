# 🤖 Apex Autonomous Support Agent

> An AI-powered customer support system that automatically reads, triages, and resolves e-commerce support tickets — without any human intervention.

```mermaid
graph TD
    classDef default fill:#1f2937,stroke:#3b82f6,stroke-width:2px,color:#f3f4f6;
    classDef highlight fill:#1e3a8a,stroke:#60a5fa,stroke-width:2px,color:#ffffff;
    
    A[Incoming Customer Ticket] --> B[Validation & Triage Engine]
    B --> C{LangGraph Agent Loop}
    C -->|Reads DB| D[get_customer / get_order / search_knowledge_base]
    C -->|Writes DB / Replies| E[issue_refund / send_reply / escalate]
    D -.->|Context Feedback| C
    E -.->|Decision Action| C
    C --> F[3-Layer Safety Net Recovery]
    F --> G[Structured Audit Log]
    
    class C highlight;
```

---

## 📌 What is this project?

The **Apex Autonomous Support Agent** is a production-grade AI application that:

1. **Reads** incoming customer support tickets (refund requests, order cancellations, product questions, etc.)
2. **Thinks** using a LangGraph + GPT-powered ReAct loop — looking up customer data, order history, and company policies
3. **Acts** by issuing refunds, cancelling orders, or escalating complex cases to a human
4. **Logs** every decision in a structured audit trail for accountability

All of this happens **automatically and concurrently** — multiple tickets are processed at the same time, just like a real support center.

It also includes a **live web dashboard** where you can watch the agent work in real-time, inspect the database, and even submit custom tickets.

---

## ✨ Key Features

| Feature | Description |
|---|---|
| 🔗 **Multi-Step Reasoning** | Agent makes 3+ tool calls per ticket (e.g. lookup customer → check order → issue refund → reply) |
| 💥 **Chaos Engineering** | Simulates flaky APIs with 14% random failure rate and automatic retry with backoff |
| 🛡️ **Business Guardrails** | Hard rules prevent wrong refunds (e.g. blocks refunds over $200, expired return windows) |
| ⚡ **Concurrent Processing** | All 20 tickets run simultaneously using `asyncio` — not one by one |
| 🔄 **3-Layer Recovery** | Even if the LLM fails or stalls, the system always sends a reply to the customer |
| 🔍 **Audit Logs** | Every tool call, reasoning step, and outcome is recorded in `data/audit_log.json` |
| 🌐 **Web Dashboard** | Full-stack React + FastAPI dashboard to watch the agent live |
| 🐳 **Docker Ready** | Single-container deployment — works on Render, Fly.io, or any cloud |

---

## 🏗️ Project Structure

```
├── apex_agent/                  # Core Python AI package
│   ├── agent/                   # LangGraph ReAct agent & prompts
│   ├── kb/                      # BM25 offline knowledge base search
│   ├── tools/                   # Mock tools (get_order, issue_refund, etc.)
│   ├── web/                     # FastAPI web server
│   ├── policy.py                # Business rules (refund eligibility, escalation)
│   └── run.py                   # CLI batch runner
│
├── frontend/                    # React + Tailwind web dashboard (source)
├── static/                      # Compiled React app (served by FastAPI)
│
├── data/                        # All database & data files
│   ├── customers.json           # Mock customer database
│   ├── orders.json              # Mock orders database
│   ├── products.json            # Product catalog
│   ├── tickets.json             # 20 benchmark support tickets
│   ├── knowledge-base.md        # Company policy document
│   └── audit_log.json           # Agent run results (auto-generated)
│
├── documentation/               # Project documentation & guides
│   ├── .env.example             # Environment variable template
│   ├── A_to_Z_Comprehensive_Guide.md
│   ├── failure_modes.md
│   └── project_guide.md
│
├── tests/                       # Unit tests
├── scripts/                     # Helper scripts
├── Dockerfile                   # Container build config
└── requirements.txt             # All Python dependencies
```

---

## ⚙️ Tech Stack

| Layer | Technology |
|---|---|
| **AI Orchestration** | [LangGraph](https://github.com/langchain-ai/langgraph) + `create_react_agent` |
| **LLM** | OpenAI `gpt-4o-mini` (or `gpt-5-nano`) via LangChain |
| **Data Validation** | Pydantic v2 |
| **Concurrency** | Python `asyncio.TaskGroup` + `Semaphore` |
| **Policy Search** | Custom Okapi BM25 offline index |
| **Web Backend** | FastAPI + Uvicorn |
| **Web Frontend** | React 19 + Vite + Tailwind CSS |
| **Containerization** | Docker (multi-stage build) |

---

## 🚀 Getting Started (Step-by-Step)

Follow these steps exactly — even if you're new to Python projects.

### Prerequisites

Make sure you have the following installed:

- **Python 3.11 or newer** → [Download Python](https://www.python.org/downloads/)
- **Node.js 18 or newer** (for the web dashboard) → [Download Node.js](https://nodejs.org/)
- **Git** → [Download Git](https://git-scm.com/)
- An **OpenAI API Key** → [Get one here](https://platform.openai.com/api-keys)

---

### Step 1 — Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME
```

---

### Step 2 — Create a Python Virtual Environment

A virtual environment keeps this project's dependencies isolated from other Python projects.

**On Windows (Command Prompt or PowerShell):**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**On Mac / Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
```

You should see `(.venv)` at the start of your terminal line. This means the virtual environment is active.

---

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
pip install -e .
```

This installs all required libraries (LangGraph, FastAPI, Pydantic, etc.) and registers the `apex_agent` package locally.

---

### Step 4 — Configure Your API Key

Copy the environment variable template:

**On Windows:**
```bash
copy documentation\.env.example .env
```

**On Mac / Linux:**
```bash
cp documentation/.env.example .env
```

Now open the `.env` file in any text editor and add your OpenAI API key:

```env
OPENAI_API_KEY=sk-proj-your-actual-key-here
```

> ⚠️ **Important:** Never share or commit your `.env` file. It is already listed in `.gitignore` for safety.

---

### Step 5 — Build the Web Dashboard (Optional but Recommended)

If you want to use the visual web interface:

```bash
cd frontend
npm install
npm run build
cd ..
```

This compiles the React app into the `static/` folder which FastAPI serves automatically.

---

## ▶️ Running the Project

You have **two ways** to use the agent:

---

### Option A — Web Dashboard (Recommended for Beginners)

Start the web server:

```bash
python -m apex_agent.web.main
```

Then open your browser and go to:

```
http://localhost:8000
```

You'll see the **Apex Support Console** — a live dashboard where you can:
- View all 20 support tickets in the queue
- Click "Run" on any ticket to watch the agent process it live
- See real-time logs (tool calls, chaos retries, reasoning steps)
- Watch the database tables update when a refund is issued
- Write and submit your own custom ticket

---

### Option B — Command Line (Batch Processing)

Run all 20 tickets concurrently from the terminal:

```bash
python -m apex_agent.run
```

To test with just 3 tickets first:

```bash
python -m apex_agent.run --limit 3
```

To disable the simulated API failures (useful for debugging):

```bash
python -m apex_agent.run --no-chaos
```

**Available flags:**

| Flag | Default | Description |
|---|---|---|
| `--limit N` | all | Process only the first N tickets |
| `--no-chaos` | off | Disable simulated API failures |
| `--tickets PATH` | `data/tickets.json` | Path to tickets file |
| `--out PATH` | `data/audit_log.json` | Where to save results |
| `--dlq PATH` | `data/dlq.jsonl` | Where to log failed tickets |

**Sample output after a run:**

```json
{
  "tickets_processed": 20,
  "tickets_in_file": 20,
  "limit": null,
  "resolved": 12,
  "escalated": 8,
  "failed": 0,
  "out": "data/audit_log.json"
}
```

---

## 🐳 Docker Deployment

If you have Docker installed, you can run the entire project (backend + frontend) in a single container:

**Build the image:**
```bash
docker build -t apex-agent .
```

**Run the container:**
```bash
docker run -p 8000:8000 -e OPENAI_API_KEY=your-key-here apex-agent
```

Then visit `http://localhost:8000` in your browser.

---

## ☁️ Deploy to the Cloud (Free on Render)

1. Push your repository to GitHub
2. Go to [render.com](https://render.com) → Create a **New Web Service**
3. Connect your GitHub repository
4. Render will auto-detect the `Dockerfile`
5. Add your `OPENAI_API_KEY` as an environment variable in Render's settings
6. Deploy!

> 💡 **Tip:** To keep your free-tier app from sleeping, use [UptimeRobot](https://uptimerobot.com) to ping `https://your-app.onrender.com/healthz` every 14 minutes.

---

## 🧪 Running Tests

To run the automated unit tests:

```bash
python -m pytest
```

All 8 tests should pass. Tests cover:
- Policy engine (refund eligibility rules)
- Thread-safe context isolation between concurrent tickets
- BM25 knowledge base search

---

## 🔧 Environment Variables Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | ✅ Yes | — | Your OpenAI API key |
| `APEX_MAX_IN_FLIGHT` | No | `4` | Max tickets processed simultaneously |
| `APEX_CHAOS_SEED` | No | random | Seed for reproducible chaos simulation |
| `APEX_TOOL_TIMEOUT_S` | No | `8` | Seconds before a tool call times out |
| `APEX_TOOL_MAX_RETRIES` | No | `4` | Max retries on tool failure |
| `APEX_CHAOS` | No | `1` | Set to `0` to disable chaos simulation |

---

## 📚 Documentation

All detailed documentation is in the `documentation/` folder:

| File | Description |
|---|---|
| [`A_to_Z_Comprehensive_Guide.md`](documentation/A_to_Z_Comprehensive_Guide.md) | Deep-dive: architecture, algorithms, diagrams |
| [`project_guide.md`](documentation/project_guide.md) | Component-level project walkthrough |
| [`failure_modes.md`](documentation/failure_modes.md) | 7 failure scenarios and how the system handles them |
| [`data/knowledge-base.md`](data/knowledge-base.md) | Company policy document used by the agent |

---

## 🗂️ How the Agent Works (Simple Version)

```
Customer Ticket
      │
      ▼
[1] Validate & Triage
    → Is it a legal threat? VIP issue? Ambiguous?
      → If yes: immediately escalate to human
      │
      ▼
[2] Concurrent Queue
    → Up to 4 tickets run at the same time
      │
      ▼
[3] LangGraph ReAct Loop
    → LLM reasons, decides which tool to call
    → Calls tools: get_customer, get_order, check_refund_eligibility, etc.
    → If API fails: retry with backoff (simulated chaos)
      │
      ▼
[4] Terminal Action
    → send_reply() → ticket resolved ✅
    → escalate()   → sent to human agent 🧑‍💼
      │
      ▼
[5] 3-Layer Safety Net (if LLM stalls)
    → Layer 1: Re-prompt the model
    → Layer 2: Force escalation
    → Layer 3: Force acknowledgment reply to customer
      │
      ▼
[6] Audit Log
    → Every decision saved to data/audit_log.json
```

---

## 🛡️ Security Notes

- **Never commit your `.env` file** — it contains your API key
- The `.gitignore` already excludes `.env` by default
- The app has no authentication on the web dashboard by default — for public deployment, add authentication before going live

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "feat: add my feature"`
4. Push to the branch: `git push origin feature/my-feature`
5. Open a Pull Request

---

## 📄 License

This project is open-source and available under the MIT License. Feel free to use and adapt it for your personal or commercial applications.

---

## ❓ Troubleshooting

**`ModuleNotFoundError: No module named 'apex_agent'`**
→ Run `pip install -e .` from the project root

**`OPENAI_API_KEY is not set`**
→ Make sure your `.env` file is in the root folder (same level as `README.md`) and contains a valid key

**`http://localhost:8000` shows nothing**
→ Make sure you built the frontend first: `cd frontend && npm install && npm run build`

**Agent always escalates and never resolves**
→ Your API key may be invalid or have no credits. Check at [platform.openai.com](https://platform.openai.com)

**Port 8000 already in use**
→ Another process is using that port. Kill it or change the port: `uvicorn apex_agent.web.main:app --port 8001`
