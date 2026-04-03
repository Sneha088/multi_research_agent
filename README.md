# 🤖 Multi-Agent Autonomous Research System

An end-to-end AI system that automatically performs academic research using a multi-agent pipeline powered by LLMs and real-time data sources.

---

## 🔥 Overview

This project simulates a **research workflow** by orchestrating multiple AI agents:

- Breaks down a research query
- Fetches relevant academic papers (arXiv + Semantic Scholar)
- Extracts insights using LLMs
- Generates a structured research report
- Critically evaluates and improves the report

Includes a **real-time interactive UI** with live streaming updates.

---

## 🧠 Architecture

### Multi-Agent Pipeline

1. **PlannerAgent**
   - Decomposes query into sub-topics and keywords

2. **SearchAgent**
   - Fetches and ranks papers from:
     - arXiv API
     - Semantic Scholar API

3. **ReaderAgent**
   - Extracts key insights using LLM

4. **ReportAgent**
   - Generates structured academic report

5. **CriticAgent**
   - Scores report quality (1–10)

6. **ImproverAgent**
   - Refines report based on feedback

---

## ⚡ Features

- 🔄 Multi-agent LLM pipeline
- 📚 Real-time academic paper retrieval
- 🧠 Automated insight extraction
- 📝 Structured research report generation
- ⚖️ Self-evaluation & iterative improvement
- 🌐 FastAPI backend with async processing
- 📡 Live progress streaming using SSE
- 🎨 Modern glassmorphism UI
- 📂 Report history + download support

---

## 🖥️ Tech Stack

### Backend
- Python
- FastAPI
- Groq API (LLaMA 3 70B)
- arXiv API
- Semantic Scholar API

### Frontend
- HTML, CSS (Glassmorphism UI)
- Vanilla JavaScript
- Server-Sent Events (SSE)

---

## 📁 Project Structure
research-agent/
│
├── agents/ # All AI agents
├── utils/ # API clients & helpers
├── static/ # JS + CSS
├── templates/ # HTML templates
├── output/ # Generated reports
├── logs/ # Runtime logs
│
├── app.py # FastAPI UI backend
├── main.py # CLI pipeline runner
├── requirements.txt
└── .env

---

## ⚙️ Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/Sneha088/multi_research_agent
cd research-agent
```

---

### 2. Create virtual environment

```bash
python -m venv venv
venv\Scripts\activate   # Windows
```

---

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Add API Key

Create a `.env` file in the root directory:

```env
GROQ_API_KEY=your_api_key_here
```

---

## ▶️ Running the Project

### 🔹 Option 1: CLI Mode

```bash
python main.py "deep learning for autonomous driving"
```

---

### 🔹 Option 2: Web UI (Recommended)

```bash
uvicorn app:app --reload
```

Open in browser:

```
http://127.0.0.1:8000
```

---

## 📊 Example Output

* Research query → decomposed into sub-topics
* Papers fetched & ranked
* Insights extracted
* Report generated (~5k–7k words)
* Quality score assigned (1–10)

---

## ⚠️ Limitations

* Depends on external APIs (rate limits may occur)
* LLM output quality varies with prompt/context
* Limited semantic search (keyword-based ranking)
* No persistent database (in-memory job storage)

---

## 🚀 Future Improvements

* Add vector search (FAISS / embeddings)
* Use better ranking (semantic similarity)
* Add PDF export
* Deploy with Docker + cloud hosting
* Add user authentication & saved sessions

---

## 📌 Key Highlights

* Real-world multi-agent system design
* Async job handling with streaming updates
* Clean separation of agents and pipeline
* Strong UI + backend integration
