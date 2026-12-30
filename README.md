<p align="center">
  <img src="assets/readme-banner.svg" alt="RAG AI document intelligence" width="100%" />
</p>

<h1 align="center">RAG AI</h1>
<p align="center"><strong>Agentic AI-Based Intelligent Document Question Answering</strong></p>
<p align="center">
  <code>React</code> · <code>FastAPI</code> · <code>LangChain</code> ·
  <code>FAISS</code> · <code>PostgreSQL</code> · <code>Gemini</code>
</p>
<p align="center">
  <a href="#features">Features</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#getting-started">Quick start</a> ·
  <a href="#tests">Tests</a>
</p>

---

RAG AI turns PDF and text documents into a conversational knowledge workspace.
Ask a question, inspect the supporting pages, and explore the answer as text
or a diagram. The project demonstrates retrieval-augmented generation and a
bounded agent workflow in a full-stack web application.

## Example questions

> **Summarize** every topic in this document, including formulas.

> **Explain** section 3 and cite the relevant pages.

> **Compare** the main findings of the selected documents.

> **Draw a flowchart** of the process described in the PDF.

## Features

- Upload PDF and TXT documents and open a dedicated chat for each upload
- Ask questions with source-page references and PDF previews
- Use Agentic Deep Search for query planning, evidence checks, and a bounded
  retrieval retry
- Generate topic-wise summaries, comparisons, and visual explanations
- Render Markdown, tables, and mathematical notation
- Save conversations in PostgreSQL with rename, pin, archive, duplicate,
  copy-for-sharing, and PDF printing
- Use Gemini, Ollama, or OpenAI as the generation provider

## Technology

| Layer | Technology |
|---|---|
| Interface | React, Vite, CSS, Lucide |
| API | Python, FastAPI, Uvicorn |
| Retrieval | LangChain components, FAISS |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 |
| Generation | Gemini API, Ollama, or OpenAI |
| Application data | PostgreSQL, psycopg |
| Documents | PyPDF, PyMuPDF, optional Tesseract OCR |

## How it works

The ingestion pipeline prepares document passages for search. At question
time, the assistant retrieves evidence and generates a response with source
references. Deep Search adds planning and review steps.

```mermaid
flowchart LR
    A[PDF or TXT] --> B[Extract and chunk]
    B --> C[Sentence embeddings]
    C --> D[FAISS index]
    Q[Question] --> E[Plan and select tool]
    E --> F[Retrieve passages]
    D --> F
    F --> G[Check evidence]
    G -->|More evidence needed| F
    G --> H[Generate and review answer]
    H --> I[Chat with citations]
    I --> J[PostgreSQL chat history]
```

Normal Search retrieves passages directly. Agentic Deep Search adds planning,
tool selection, evidence checking, and answer review. The workflow permits
one additional retrieval when the evidence check requests it.

## Getting started

### Prerequisites

- Python 3.11
- Node.js with npm
- PostgreSQL and a database named `rag_ai`
- A Gemini API key, or a configured alternative provider
- Tesseract OCR for scanned PDFs, if needed

### 1. Configure the backend

Run these commands from the repository root in PowerShell.

```powershell
Copy-Item .env.example .env
notepad .env
```

Set the database connection and your provider settings in `.env`.

```env
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/rag_ai
LLM_PROVIDER=gemini
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
```

Use a model available to your Google AI Studio project. For Ollama, set
`LLM_PROVIDER=ollama`, start Ollama, and pull the model specified by
`OLLAMA_MODEL`. Keep `.env` local.

### 2. Create the database

In pgAdmin, register your PostgreSQL server if needed. Right-click
**Databases → Create → Database**, enter `rag_ai`, and save. The backend
creates its tables on startup.

### 3. Start the API

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

The API documentation is available at http://127.0.0.1:8000/docs.

### 4. Start the interface

Open a second PowerShell terminal from the repository root.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173. Keep both terminals running.

### 5. Use the assistant

1. Create an account and sign in.
2. Attach a PDF or TXT file and send a question.
3. Open the document chat from the sidebar.
4. Choose **Agentic Deep Search** for the planning and review workflow.
5. Choose **Text + Diagram** for a visual explanation.

The first document upload may take longer while the embedding model downloads.
Scanned PDFs require Tesseract to extract text. Equation extraction depends on
the PDF's text encoding.

## Project structure

```text
.
├── api.py                       FastAPI endpoints
├── agent.py                     Planning, retrieval and generation
├── auth.py                      Account and session handling
├── config.py                    Environment configuration
├── database.py                  PostgreSQL data access
├── ingestor.py                  PDF/TXT extraction and chunking
├── embeddings.py                Sentence embedding model
├── retriever.py                 FAISS indexing and search
├── migrate_sqlite_to_postgres.py Optional legacy data import
├── test_agent_workflow.py       Workflow unit tests
├── requirements.txt             Python dependencies
├── .env.example                 Configuration template
└── frontend/                    React application
```

Uploads, FAISS indexes, and generated previews are created locally and excluded
from version control.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest test_agent_workflow
cd frontend
npm.cmd run build
```

The workflow tests use mocked model responses. Run a live upload and question
against your configured provider to verify the complete setup.

## Optional SQLite import

For an older installation, configure an empty PostgreSQL database and run
the following before starting the application.

```powershell
.\.venv\Scripts\python.exe migrate_sqlite_to_postgres.py logs.db
```

The original SQLite file is left unchanged. Keep the matching local uploads
and FAISS index if you want to reuse old documents.

## Limitations

Answers and diagrams depend on the extracted text and model output. Tables,
scanned equations, and exact section matches may require manual review.
Deep search and diagram generation make additional model calls.
## 🎥 Project Demo


https://github.com/user-attachments/assets/8f728564-8789-4b4c-a769-cf0b82ae967e

