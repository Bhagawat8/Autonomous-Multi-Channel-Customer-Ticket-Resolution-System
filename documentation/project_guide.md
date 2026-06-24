# Apex Autonomous Support Agent - Detailed Project Manual (A to Z)

Welcome to the comprehensive technical documentation for the **Apex Autonomous Support Agent**. This manual provides a deep-dive, A-to-Z breakdown of the project’s mission, architecture, components, resilience models, user interface, and deployment blueprints.

---

## 1. Executive Summary & Mission
The **Apex Support Agent** is a production-grade, asynchronous AI application designed to triage and resolve e-commerce customer support tickets autonomously. In a typical e-commerce environment, support agents are overwhelmed with repetitive tickets (refund checks, tracking lookups, cancellations, and product inquiries). 

Apex solves this by introducing a **hybrid agentic workflow**:
1. **Empathetic AI Reasoning**: Uses **LangGraph** and **GPT-5-Nano** to reason through tickets, retrieve customer records, inspect orders, check catalog criteria, and draft human-like emails.
2. **Deterministic Guardrails**: Protects business margins by wrapping AI reasoning in strict, Python-coded rules (e.g. auto-denying refunds > $200, routing post-window warranty claims to specialist queues, and validating customer tiers).
3. **Resilience & Chaos Engineering**: Assumes that internal database APIs are unreliable and flaky. It simulates transient timeouts and HTTP 500s, using transactional retries and exponential backoff.
4. **Three-Layer Recovery**: Guarantees that every ticket reaches a deterministic terminal state (either resolved or escalated) and that the client always receives a response—even if the LLM crashes or runs out of tokens.
5. **Interactive Full-Stack Interface**: Displays ticket runs, intermediate reasoning steps, simulated chaos retries, and reactive database mutations in a gorgeous Vite-React-Tailwind console.

---

## 2. High-Level System Architecture

The following flowchart details the complete, end-to-end lifecycle of a customer ticket as it flows through the Apex system:

```mermaid
flowchart TD
    %% Ingestion Layer
    subgraph Ingestion["1. Ingestion & Validation"]
        A[Customer Ticket Ingest] -->|Pydantic Validation| B(Ticket Schema / domain.py)
    end

    %% Triage Layer
    subgraph Triage["2. Deterministic Pre-Flight Triage"]
        B --> C[Signal Inference / policy.py]
        C --> D{Preflight Escalation Trigger?}
        D -->|Yes: Legal/Disputes/Vague| E[Immediate Escalation Flag]
        D -->|No: Standard Query| F[Assign Concurrent Queue]
    end

    %% Processing Queue
    subgraph Concurrency["3. Asynchronous Queue Runner"]
        F --> G[asyncio.TaskGroup Queue]
        G -->|asyncio.Semaphore Constraint| H[Thread-Isolated Context / contextvars]
    end

    %% Agentic Reasoning
    subgraph Agent["4. LangGraph ReAct Loop"]
        H --> I[SYSTEM_PROMPT Grounding]
        I --> J[create_react_agent / gpt-5-nano]
        J --> K{Call API Tools?}
    end

    %% Tools & Resilience
    subgraph Tools["5. Mock Store & Chaos Transport"]
        K -->|Invoke Tool| L[ChaosTransport Flaky Wrapper]
        L -->|14% Simulated Crash| M{Failure Triggered?}
        M -->|Yes| N[Exponential Backoff / Retries]
        N -->|Success / Exhausted| O[Mock Store Database / store.py]
        O -->|Thread-Safe Mutex Lock| P[ApexMutableState Updates]
        P -->|Return Payload| J
    end

    %% RAG search
    subgraph RAG["6. Offline Policy Search"]
        K -->|search_knowledge_base| Q[BM25 Index / kb/]
        Q -->|Retrieve policy chunks & citations| J
    end

    %% Fallback Recovery
    subgraph Recovery["7. Three-Layer Terminal Recovery"]
        J --> R{Terminal Action Called?}
        R -->|No: LLM Stalled| S[1. Repair Prompt Loop]
        S --> T{Repair Successful?}
        T -->|No| U[2. Forced Escalation Action]
        U --> V[3. Forced Reply Action]
        R -->|Yes: send_reply / escalate| W[Compile Results]
        V --> W
    end

    %% Audit Log Output
    subgraph Output["8. Structured Logging & Auditing"]
        W --> X[Generate Audit Decision Record]
        X --> Y[audit_log.json / dlq.jsonl]
    end

    %% Styles
    classDef layer font-weight:bold,fill:#0f172a,stroke:#334155,stroke-width:2px;
    class Ingestion,Triage,Concurrency,Agent,Tools,RAG,Recovery,Output layer;
```

---

## 3. Codebase Component Deep-Dive

The project is structured with a modular, package-based architecture:

```
├── apex_agent/
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py             # LangGraph agent definitions
│   │   └── prompts.py           # System prompts & repair templates
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── chaos.py             # Upstream failure simulator
│   │   ├── context.py           # Per-ticket isolated ContextVars
│   │   ├── impl.py              # Mock tools implementations
│   │   └── store.py             # Transactional, thread-safe memory DB
│   ├── kb/
│   │   ├── __init__.py
│   │   ├── chunking.py          # Markdown header segmenter
│   │   └── search.py            # Okapi BM25 offline search index
│   ├── web/
│   │   ├── __init__.py
│   │   └── main.py              # FastAPI Web Backend Server
│   ├── audit.py                 # Structured logs compiler
│   ├── config.py                # Environment configuration loader
│   ├── dlq.py                   # Dead-letter queue utility
│   ├── domain.py                # Pydantic v2 schemas and models
│   ├── loaders.py               # JSON databases loading helpers
│   ├── policy.py                # Deterministic return/warranty rules
│   └── run.py                   # Main concurrent CLI runner
```

### A. Core Backend Engine (`apex_agent/`)
* **`domain.py`**: Defines strict type annotations and validation logic for `Customer`, `Order`, `Product`, and `Ticket` objects using **Pydantic v2**. This represents the absolute source of truth for system schemas.
* **`policy.py`**: A pure Python deterministic rule validator.
  * *`compute_refund_eligibility`*: Checks if an order is within its return window fallback, handles VIP management exemptions, detects online-registered items, and evaluates if the total refund exceeds the **$200** limit. If a refund is blocked (due to category-specific rules, price limit, or warranty state), it outputs a precise customer-facing reason string.
  * *`should_escalate_due_to_kb_rules`*: Programmatically triggers escalation if a ticket contains threatening bank dispute references, VIP/Premium tier self-declarations, or replacement requests for damaged goods (replaces standard refund workflows).
* **`run.py` & Concurrency Management**:
  * Processes tickets concurrently using **`asyncio.TaskGroup`**.
  * Restricts active server load using **`asyncio.Semaphore`** (default: maximum 4 concurrent jobs).
  * Uses **`contextvars`** to provide isolated ticket contexts. For example, if Ticket A completes an eligibility check, a transient authorization token is stored *only* inside Ticket A's local context, preventing Ticket B from executing a fraudulent refund.

### B. Agent & Prompts (`apex_agent/agent/`)
* **`graph.py`**: Constructs the state graph using LangGraph's prebuilt ReAct agent framework. It binds the ChatOpenAI model (`gpt-5-nano`) to our custom mock tool suite.
* **`prompts.py`**:
  * *`SYSTEM_PROMPT`*: Instills the agent's core instructions. It enforces that dates, status logs, and customer profiles are untrusted data if stated by the customer—only verified tool outputs are accepted. It mandates that at least **3 tool calls** must be made before drafting a final customer response.
  * *`terminal_repair_user_message`*: A structured template fed back into the model's context if it tries to exit the loop without calling a terminal tool.

### C. Mock Tools & Thread-Safe State Store (`apex_agent/tools/`)
* **`store.py` (`ApexMutableState`)**: Simulates the backend store database in memory. Mutating operations (such as processing refunds or cancelling orders) use a **`threading.Lock()`** to serialize writes, preventing index corruptions or race conditions under high concurrent loads.
* **`impl.py`**: Defines the LangChain tools exposed to the agent:
  * `get_customer(email)`: Fetches verified customer tiers.
  * `list_customer_orders(email)` & `get_order(order_id)`: Fetches purchase history and deadlines.
  * `get_product(product_id)`: Retrives categorization parameters.
  * `search_knowledge_base(query)`: Queries local policy data.
  * `check_refund_eligibility(order_id)`: authorizes refund in per-ticket context.
  * `issue_refund(order_id, amount)`: Commits the refund (fails if unauthorized).
  * `cancel_order(order_id)`: Cancels the order if processing.
  * `send_reply` / `escalate`: Triggers ticket completion.
* **`chaos.py` (`ChaosTransport`)**:
  * Acts as a middleware wrapper around all tool API calls.
  * Simulates realistic infrastructure instability by randomly injecting transient network failures with a **14% probability**.
  * Catches `ToolChaosError` and automatically retries using **exponential backoff with jitter** up to the configured retry threshold.

### D. Offline Knowledge Index (`apex_agent/kb/`)
* **`chunking.py`**: Recursively splits `knowledge-base.md` on level-2 headings (`##`) to create semantic document nodes.
* **`search.py`**: Implements a lightweight, local **Okapi BM25 Index** that tokenizes policies and scores matching chunks based on query frequencies. This enables the agent to fetch relevant policy text offline and cite sections accurately in customer emails.

### E. ASGI Web Application (`apex_agent/web/`)
* **`main.py`**: Houses the **FastAPI ASGI application** that powers the interactive showcase dashboard.
* **Static Assets Serving**: Mounts the `/static` path to serve the compiled Vite React frontend directly. Redirection is handled from `/` straight to `/static/index.html` to prevent cold routing.
* **Reactive REST API**:
  * `GET /api/data`: Returns a serialized JSON snapshot of customers, orders, products, and tool actions from memory.
  * `POST /api/run-ticket`: Spawns a background threadpool (`asyncio.to_thread`) to run a single ticket through the agent concurrently, ensuring the FastAPI web server thread is never blocked. Returns a completed evaluation record.

---

## 4. Vite-React-Tailwind Frontend Dashboard

To make this project a stunning showcase, the user interface acts as a **Modern Customer Support Console**:

* **Charcoal-Gray Glassmorphic UI**: Uses standard **Tailwind CSS v3** to build a modern dark-mode admin portal.
* **Live Ticket Queue**: Displays standard tickets in a left-sidebar panel. Includes a **Custom Ticket Composer** where visitors can write custom subject titles and email bodies to test the agent on the spot.
* **Log Console Terminal Simulator**: Streams real-time intermediate logs from the agent run (e.g., triage signals, tool parameters, simulated chaos timeouts/retries, and execution outcomes) with precise delays, making the agent's reasoning process visible.
* **Reactive Database Tables**: Displays interactive data tables of `customers`, `orders`, and `products`. **When the agent resolves a ticket and issues a refund, React state hooks instantly update the Orders table rows**, displaying the updated backend database status in real-time!
* **Markdown Policy Viewer**: Renders the policies from `knowledge-base.md` directly in the UI to demonstrate policy grounding.

---

## 5. Resilience & Failure Recovery Matrix

Apex is built with **defense-in-depth safety layers**:

| Failure Mode | Detection System | System Recovery Action |
|:---|:---|:---|
| **Transient API Timeouts / 500s** | `ChaosTransport` interceptor catches `ToolChaosError`. | Retries with **exponential backoff + jitter** up to 4 times. |
| **Ambiguous Tickets (Missing IDs)** | Deterministic pre-flight triage (`policy.py`). | Calls email lookup tools, drafts targeted clarifying questions (`send_reply`), or escalates. |
| **Database Concurrency Contention** | `threading.Lock` inside `ApexMutableState`. | Serializes concurrent writes to block data corruption or race conditions. |
| **Model Stalls Without Final Action** | `run_ticket` checks LangChain message history for `send_reply`/`escalate`. | **3-Layer Recovery Pipeline**:<br>1. *Repair Loop*: Re-prompts the model.<br>2. *Forced Escalation*: Programmatically flags escalation.<br>3. *Forced Reply*: Dispatches a polite acknowledgment email. |
| **API Token Limits / Crashes** | `_safe_invoke` wraps `agent.invoke()` in try/except blocks. | Skips the repair loop, triggers forced human escalation, and sends a default acknowledgment reply. |
| **VIP / Premium Privilege Fraud** | Hard check against `get_customer` output. | Prevents self-declared client assertions; auto-escalates on database mismatch. |
| **Irreversible Refund Spoofing** | Per-ticket isolated ContextVar verification. | `issue_refund` is blocked unless `check_refund_eligibility` was successfully executed in the current session. |

---

## 6. Setup, Local Execution & Deployment

### A. Local Setup (CLI & Web)
1. **Prepare Virtual Environment**:
   ```bash
   python -m venv .venv
   source .venv/Scripts/activate  # On Windows Git Bash: source .venv/Scripts/activate
   ```
2. **Install Package**:
   ```bash
   pip install -r requirements.txt
   pip install -e .
   ```
3. **Environment Config**: Copy `documentation/.env.example` to `.env` in the root folder and configure `OPENAI_API_KEY`.
4. **Compile React Frontend**:
   ```bash
   cd frontend
   npm install
   npm run build                 # Compiles React app into ../static/
   cd ..
   ```
5. **Start Web Server**:
   ```bash
   python -m apex_agent.web.main
   ```
   Open **`http://localhost:8000/`** in your browser!

---

### B. Deployment to Render (Free Tier Blueprint)

To deploy this project to **Render** completely free of cost as a **Single-Container Full-Stack App**:

1. **GitHub Sync**: Push your complete repository (including the `frontend/` directory and built `static/` files) to GitHub.
2. **Create Render Service**: Link your GitHub account to Render, select **New Web Service**, and point it to your repository.
3. **Docker Deployment**: Render will detect your `Dockerfile` automatically.
   - It performs **Stage 1 (Node)**: Installs npm modules and compiles the React app.
   - It performs **Stage 2 (Python)**: Installs Python dependencies, copies compiled React assets into `/app/static`, and runs the FastAPI web app.
4. **Environment Variables**: Add your `OPENAI_API_KEY` inside Render's web dashboard settings.
5. **Keep-Alive Monitor**: To prevent Render's free tier from sleeping after 15 minutes of inactivity:
   - Configure a free account on [cron-job.org](https://cron-job.org) or [UptimeRobot](https://uptimerobot.com).
   - Direct a GET request ping to `https://<your-render-url>.onrender.com/healthz` every **14 minutes**. This keeps your showcase live, responsive, and completely free of cold starts during portfolio presentations!
