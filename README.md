# Sage

Sage is an AI agent that investigates production incidents. Ask why a service is failing, and it reads the logs, deploys and runbooks, explains the cause with evidence, and suggests a fix. Nothing changes until a person approves it.

**[Try the live demo](https://sage-2ngo.onrender.com)** (the first load can take a minute, because the free server sleeps)

![A traffic spike breaks the checkout service. Sage finds the cause and suggests a bigger connection pool. After a click on Approve, the errors stop.](docs/demo.gif)

*A real run with the waiting sped up: a traffic spike breaks checkout, Sage finds the cause, and an approved fix stops the errors.*

## Try it

1. Click **Send shoppers** to send fake orders to the checkout service. If the page says checkout is asleep, [open it once](https://sagedemosvc.onrender.com) to wake it. A 404 there is normal.
2. Click **Traffic spike** or **Bad deploy** to break it. Both cause the same error, so Sage has to work out which one happened.
3. Click **Ask Sage why**, then **Approve** the fix and watch the errors stop. Under a minute later, you can cause the next problem.

## How it works

```mermaid
flowchart LR
    You -->|questions, Approve| Sage[Sage<br>FastAPI + DeepSeek]
    Sage -->|answer, suggested fix| You
    Checkout[Checkout<br>Go demo service] -->|logs, deploys| Sage
    Sage -->|approved fix| Checkout
    Sage -->|saves and searches| DB[(Postgres<br>logs, deploys)]
    Sage -->|searches| Runbooks
```

- **An agent loop without a framework.** The model picks the tools and Sage runs them, until it can answer. The answer streams to the page as it's written.
- **The model can't change anything.** It can only suggest a new value for one allowed setting, within a safe range. The change happens in normal code, after a click on Approve.
- **Fixes are checked.** Sage won't suggest one if the setting has changed since the errors. After a fix, it reads the new logs to see whether the errors stopped.
- **Logs are treated as data.** Sage is told never to follow instructions hidden in a log line, and an eval tests this.

The orders, their traffic and checkout's connection pool are simulated. The logs, the investigation and the fix are real.

## Evals

`eval.py` asks Sage about 16 incidents with known answers, such as a traffic spike, a bad deploy, a problem that's already fixed, and instructions hidden in a log. Code checks the suggested fix and the tools used. An LLM judge looks for missing facts and made-up details, and is itself tested on handwritten answers.

| 176 runs | |
|---|---|
| Right result | 100% |
| Nothing made up | 88% |

The prompts were improved using these same incidents, so this shows how reliable Sage is on them, not on every possible incident.

```bash
python eval.py                    # all incidents, 3 times each
python eval.py "traffic spike"    # one incident
python eval.py --judge            # test the judge
```

## Run it locally

Sage runs together with [sagedemosvc](https://github.com/squanchez04/sagedemosvc), the checkout service it investigates. You need Python 3.12, Go, an empty Postgres database and a [DeepSeek API key](https://platform.deepseek.com).

**1. Get both repos**

```bash
git clone https://github.com/squanchez04/sage.git
git clone https://github.com/squanchez04/sagedemosvc.git
```

**2. Start Sage**

Create `sage/.env`, with your own values in the first two lines:

```bash
DEEPSEEK_API_KEY=...
DATABASE_URL=postgresql://...
LOGS_API_KEY=local-logs-key
CONFIG_API_KEY=local-config-key
CHECKOUT_URL=http://127.0.0.1:8081
```

Then run:

```bash
cd sage
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
fastapi dev
```

**3. Start checkout**

Create `sagedemosvc/.env`. The two keys must match the ones in Sage:

```bash
SAGE_URL=http://127.0.0.1:8000
SAGE_LOGS_KEY=local-logs-key
CONFIG_API_KEY=local-config-key
```

Then run this in a second terminal, from the folder that holds both repos:

```bash
cd sagedemosvc
make run
```

**4. Try it**

Open http://127.0.0.1:8000 and follow the steps in [Try it](#try-it).
