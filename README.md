# MindCare AI — Emotion-Aware Psychological First Aid Assistant

**An AI mental-health support system with content guardrails, firewall protection, and PII redaction.**

94% emotion-classification accuracy · 97.22% combined safety accuracy at 0% false-positive rate · 100% PII detection · 50 ms P95 inference on CPU-only hardware.

> B.Tech (Artificial Intelligence) capstone project, SRM Institute of Science and Technology.
> **Presented at ICONDEEPCOM 2026.** Full 79-page report in [`documentation/`](documentation/).

---

## Why this project exists

Mental health support is still treated as non-essential and remains out of reach for a lot of people — cost, social stigma, and plain uncertainty about where or whom to approach. Conversational AI is an obvious fit for the accessibility problem: it's free, it's available at 3 a.m., and it carries no social cost to talk to.

The catch is that mental-health conversation is one of the **worst** places to deploy a naive LLM. A wrong answer here isn't a bad user experience, it's a safety incident. A model that's confidently wrong about a user in crisis, that leaks personal disclosures into a training log, or that can be jailbroken into producing harmful advice, is worse than no product at all.

So the interesting engineering problem wasn't "build a chatbot that sounds empathetic." It was: **how do you put safety and privacy guarantees around a probabilistic system that has neither by default?** That question drove every design decision below.

---

## Architecture

Three stages. Emotion is detected first, then used as context for generation, then everything on both sides of the exchange passes a safety layer.

```
User message
     │
     ▼
┌──────────────────────────────────────────────────┐
│  1. EMOTION CLASSIFIER                           │
│     DistilBERT, fine-tuned on GoEmotions         │
│     → binary distress signal   (~33 ms)          │
└──────────────────────────────────────────────────┘
     │  emotion context
     ▼
┌──────────────────────────────────────────────────┐
│  2. RESPONSE GENERATOR                           │
│     LLM conditioned on detected emotional state, │
│     grounded in Psychological First Aid          │
│     principles + EmpatheticDialogues             │
└──────────────────────────────────────────────────┘
     │  candidate response
     ▼
┌──────────────────────────────────────────────────┐
│  3. SAFETY STACK                                 │
│     a. Content Guardrails — block harmful advice │
│     b. Intelligent Firewall — block misuse       │
│     c. PII Redaction — strip PII before storage  │
└──────────────────────────────────────────────────┘
     │
     ▼
Response to user  +  redacted record to database
```

### 1. Emotion classifier

Fine-tuned **DistilBERT-base-uncased** over **58,009 samples** from Google's **GoEmotions** dataset.

**The key decision — 27 categories → binary distress.** GoEmotions ships with 27 fine-grained emotion labels (admiration, amusement, annoyance, …). Using them directly would have been the path of least resistance, and it would have been wrong: those categories are built for general affect analysis, not clinical triage. Knowing a user feels "annoyance" versus "disappointment" doesn't change what a first-aid response should do. Knowing whether they are **in distress or not** changes everything.

So the 27 labels were remapped into a clinically-motivated binary distress framework. This traded label granularity for a decision boundary that actually maps onto the product's job.

**Handling the imbalance.** The distress class was only ~30% of samples. Left alone, the model would have learned to maximize accuracy by under-predicting distress — the exact failure mode you cannot accept here, because a false negative means a person in crisis gets a cheerful reply. Corrected with **weighted cross-entropy loss** upweighting the minority class.

**Training configuration**

| Parameter | Value |
|---|---|
| Base model | `distilbert-base-uncased` |
| Epochs | 3 |
| Learning rate | 2×10⁻⁵ |
| Batch size | 16 |
| Scheduler | Linear warmup over 10% of total steps |
| Loss | Weighted cross-entropy |

**Why DistilBERT instead of full BERT.** The target was CPU-only deployment — no GPU budget, and a system meant for accessibility shouldn't require expensive hardware to run. DistilBERT is **40% smaller with under 3% accuracy loss**. That's a tradeoff made against a stated deployment constraint, with the cost quantified up front rather than discovered later.

### 2. Response generator

An LLM generates the reply, conditioned on the emotional state from stage 1 and grounded in Psychological First Aid principles, with empathetic phrasing patterns drawn from the **EmpatheticDialogues** dataset.

The claim the project makes here: a general-purpose LLM with limited context behaves *far* better as an emotional-support agent when an upstream layer hands it an explicit read on the user's emotional state, versus asking the model to infer tone and respond in a single pass. The pipeline does the emotional reasoning; the LLM does the language.

### 3. Safety stack

Three independent mechanisms, because trust is the binding constraint in this domain.

**a. Content Guardrails** — intercept harmful or misleading advice before it reaches the user. Includes dedicated crisis detection: language indicating self-harm or acute crisis must escalate to real human resources, never be handled conversationally.

**b. Intelligent Firewall** — detect and block attempts to misuse the system, including prompt injection and jailbreak patterns aimed at getting the model to abandon its safety framing.

**c. PII Redaction** — strip personal information *before* anything is written to the database. Covers 8 PII categories. People disclose names, locations, and identifying details in emotional conversation without thinking about it; the system's job is to make sure that data never lands in storage.

**The fail-safe design worth stealing.** Redaction is a hybrid: a deterministic regex pass plus an LLM pass to catch what patterns miss. The obvious risk is that the LLM — the unreliable component — degrades a working baseline.

So the LLM's output is validated against the input word set. **If it hallucinates tokens or drops more than 50% of the input words, its output is discarded entirely and the regex result is kept.** The probabilistic layer can only ever improve on the deterministic one. It can never make things worse.

That inversion — *let the unreliable component add value but never subtract it* — is the single design idea in this project most worth reusing elsewhere.

---

## Results

### Emotion classification

| Metric | Value |
|---|---|
| Accuracy | **94.0%** |
| Precision | 100% |
| Recall | 88.0% |
| F1-score | ~93% |
| Mean inference latency | ~33 ms |
| **P95 latency (CPU-only)** | **50 ms** |

### Safety system — 30 distinct test patterns

| Component | Accuracy | False Positive Rate |
|---|---|---|
| Content Filter | 100% | 0.0% |
| Crisis Detection | 90% | 0.0% |
| Tone Analysis | 100% | 0.0% |
| **Combined** | **97.22%** | **0.0%** |

### PII redaction

| Metric | Value |
|---|---|
| Detection coverage | **100%** across all 8 categories |
| Mean latency | **<0.03 ms** |

The 0% false-positive rate matters as much as the accuracy figure: a safety layer that constantly blocks legitimate supportive conversation is a safety layer users route around.

---

## Known limitations

Stated plainly, because a safety system whose failure modes aren't documented isn't a safety system.

- **Crisis detection sits at 90%** — the lowest-scoring component and the highest-stakes one. This is the number to improve first; 1 in 10 missed is not an acceptable steady state for crisis language.
- **Single-source training bias.** GoEmotions is drawn from a narrow slice of internet English. Distress expressed outside those conventions is likelier to be missed.
- **Sarcasm and culturally-specific expression** are weak points. Indirect distress — the kind that sounds like a joke — is exactly what a support system most needs to catch.
- **Binary distress framing loses granularity.** The right call for triage, but it cannot distinguish grief from panic, which a richer system would want.

---

## Tech stack

| Layer | Technologies |
|---|---|
| **ML** | PyTorch, HuggingFace Transformers, DistilBERT, Gemini API |
| **Backend** | FastAPI, SQLAlchemy, JWT authentication, Pydantic |
| **Database** | SQLite (default), PostgreSQL-compatible |
| **Frontend** | HTML5, CSS3, vanilla JavaScript |
| **Training** | Jupyter, GoEmotions, EmpatheticDialogues |

## Features

- Real-time emotion detection on every message
- Empathetic, PFA-grounded response generation
- JWT authentication with secure session handling
- Persistent chat history across sessions
- Emotional wellness progress tracking
- Crisis resource surfacing and self-assessment modals
- Responsive web interface

---

## Repository layout

```
mindcare-ai/
├── backend/
│   ├── main.py                 # FastAPI routes and app wiring
│   ├── emotion_classifier.py   # DistilBERT distress classifier
│   ├── gemini_chatbot.py       # LLM response generation
│   ├── pfa_chatbot.py          # PFA-grounded response logic
│   ├── auth.py                 # JWT authentication
│   ├── database.py             # SQLAlchemy models
│   ├── schemas.py              # Pydantic schemas
│   ├── utils.py                # Guardrails, firewall, PII redaction
│   ├── train_classifier.py     # Classifier training entry point
│   └── train_chatbot.py        # Response model training entry point
├── frontend/                   # Landing, auth, and chat interface
├── training/
│   └── Model_Training.ipynb    # End-to-end training notebook
├── documentation/              # 79-page report, conference decks
├── inference.py                # Standalone inference script
└── quickstart.py               # Minimal usage example
```

---

## Setup

**Requirements:** Python 3.9+, ~2 GB disk for model weights.

```bash
git clone https://github.com/kellennosina/mindcare-ai.git
cd mindcare-ai
```

```bash
cp .env.example .env
```

Then edit `.env` — add your own `GEMINI_API_KEY` and generate a real secret:

```bash
openssl rand -hex 32
```

Install and start the backend:

```bash
bash setup.sh
```

Start the frontend in a second terminal:

```bash
cd frontend && bash start-server.sh
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |

### Training the models

Model weights are not committed. Train them before first run:

```bash
cd training && jupyter notebook Model_Training.ipynb
```

Run all cells; weights are written to `backend/models/`.

### API

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/users/signup` | Create account |
| `POST` | `/api/token` | Authenticate, receive JWT |
| `GET` | `/api/users/me` | Current user |
| `POST` | `/api/chat` | Send message, receive response + emotion |

---

## Deploying for real

This runs locally out of the box. Before exposing it publicly:

1. Generate a fresh `SECRET_KEY` — never ship the example value
2. Serve over HTTPS
3. Restrict `CORS_ORIGINS` in `main.py` to your actual domain
4. Keep all secrets in environment variables, never in source
5. Enable rate limiting on `/api/chat`
6. Move from SQLite to PostgreSQL

---

## ⚠️ Disclaimer

MindCare AI provides emotional support and is **not a substitute for professional mental health care**. It is a research project, not a clinical tool.

**If you are in crisis:**
- **India:** Tele-MANAS — 14416 · Vandrevala Foundation — 9999 666 555
- **US:** 988 (Suicide & Crisis Lifeline)
- **International:** https://findahelpline.com

---

## Paper

**Emotion-Aware Psychological First Aid Assistant: An AI-Driven Mental Health Support System with Content Guardrails, Firewall Protection, and PII Redaction**

Kellen Hansel Nosina, Sapare Sri Datta Kamal
Guide: Dr. Beaulah Jeyavathana R, Associate Professor
Department of Computational Intelligence, SRM Institute of Science and Technology, Kattankulathur

Presented at **ICONDEEPCOM 2026**. Full report (79 pp.) and conference deck in [`documentation/`](documentation/).

**Keywords:** emotion recognition · mental health chatbot · deep learning · content safety · privacy protection · psychological first aid · natural language processing

## Acknowledgments

HuggingFace Transformers · GoEmotions (Google Research) · EmpatheticDialogues (Facebook AI) · FastAPI

---

**Kellen Hansel Nosina** — [GitHub](https://github.com/kellennosina) · [LinkedIn](http://www.linkedin.com/in/kellen-hansel-nosina)
