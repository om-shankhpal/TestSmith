# TestSmith

### AI-Powered API Testing & Quality Assurance Platform

TestSmith is an AI-powered API testing platform that transforms OpenAPI specifications into structured test scenarios, executes approved API requests, analyzes failures, and generates detailed QA reports.

It combines a controlled five-agent workflow with a deterministic HTTP execution engine, so AI handles test planning and analysis while actual API requests and assertions are performed by application code.

**Live Demo:** https://testsmith.netlify.app  
**Repository:** https://github.com/om-shankhpal/TestSmith

---

## Overview

API testing often involves manually understanding API documentation, writing test cases, executing requests, investigating unexpected responses, and preparing reports.

TestSmith streamlines this workflow:

1. Submit an OpenAPI 3.x JSON specification.
2. Parse and validate the API definition.
3. Generate test scenarios using specialized AI agents.
4. Convert scenarios into structured test cases.
5. Execute approved requests using HTTPX.
6. Validate actual responses against expected behavior.
7. Analyze failures and generate a QA report.
8. Persist test runs and reports in PostgreSQL.

## Architecture

```mermaid
flowchart TD
    A[OpenAPI Specification] --> B[OpenAPI Parser]
    B --> C[Planner Agent]
    C --> D[Generator Agent]
    D --> E[Executor Agent]
    E --> F[HTTPX Execution Engine]
    F --> G[Execution Results]
    G --> H[Analyzer Agent]
    H --> I{Additional Testing Needed?}
    I -->|Yes, within limits| C
    I -->|No| J[Reporter Agent]
    J --> K[QA Report]
    K --> L[(Neon PostgreSQL)]
    L --> M[React Dashboard]
```

### Five-Agent Workflow

| Agent | Responsibility |
|---|---|
| Planner | Identifies meaningful API test scenarios. |
| Generator | Converts scenarios into structured test cases. |
| Executor | Coordinates approved test execution. |
| Analyzer | Investigates failures and identifies possible inconsistencies. |
| Reporter | Produces a structured QA report. |

LangGraph coordinates agent execution, shared state, and conditional workflow routing.

**Important design decision:** The LLM does not execute arbitrary code or make unrestricted network requests. HTTPX performs actual requests, and deterministic application logic validates the responses.

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy |
| AI | Google Gemini |
| Agent orchestration | LangChain, LangGraph |
| HTTP execution | HTTPX |
| Response validation | JSON Schema |
| Frontend hosting | Netlify |
| Backend hosting | Render |
| Version control | Git, GitHub |

## Key Features

- **OpenAPI processing:** Parses and validates supported OpenAPI 3.x JSON specifications.
- **AI-powered test planning:** Generates meaningful test scenarios based on documented API behavior.
- **Structured test generation:** Converts scenarios into validated test case definitions.
- **Controlled execution:** Uses HTTPX for real API requests and deterministic assertions.
- **Failure analysis:** Examines execution evidence and identifies potential API inconsistencies.
- **Automated reporting:** Generates readable QA reports based on actual execution results.
- **Persistent history:** Stores test runs, execution results, agent activity, and reports in PostgreSQL.
- **Owner authentication:** Protects application operations using server-verified authentication and secure session cookies.

## Security and Execution Limits

TestSmith is designed with controlled API execution rather than unrestricted AI-generated requests.

| Restriction | MVP Limit |
|---|---|
| Supported HTTP methods | GET, HEAD |
| OpenAPI format | OpenAPI 3.x JSON |
| Maximum test cases per run | 10 |
| Maximum analysis rounds | 1 |
| Simultaneous active runs | 1 |
| HTTP request timeout | 5 seconds |
| Maximum response body | 1 MB |
| Execution mode | Synchronous |
| Parameterized endpoint paths | Not supported |

Additional protections include:

- HTTPS-only API targets.
- Blocking localhost, private, loopback, link-local, and reserved destinations.
- DNS and actual connection destination validation.
- Protection against DNS rebinding.
- Automatic redirects disabled.
- Server-side validation of generated test cases.
- Secrets stored in backend environment variables.
- No arbitrary shell or Python execution by AI agents.

## Local Development

### Prerequisites

- Python 3.14+
- Node.js 22+
- npm
- PostgreSQL database
- Google Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/om-shankhpal/TestSmith.git
cd TestSmith
```

### 2. Backend Setup

Create and activate a virtual environment:

**Windows PowerShell**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.lock.txt
```

Configure the backend environment using the provided `.env.example` as a reference.

Required configuration includes:

```env
DATABASE_URL=your_postgresql_connection_string
GEMINI_API_KEY=your_gemini_api_key
OWNER_PASSWORD=your_owner_password
SESSION_SECRET=your_session_secret
SESSION_COOKIE_SECURE=false
```

Use strong private values for credentials and never commit your `.env` file.

Start the backend:

```powershell
uvicorn app.main:app --reload
```

The backend will run at:

```text
http://localhost:8000
```

Health endpoint:

```text
http://localhost:8000/api/health
```

### 3. Frontend Setup

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server will display its local URL in the terminal.

The frontend uses the `/api` route for backend communication. Configure the development proxy appropriately when running the frontend and backend locally.

## Deployment

TestSmith is deployed using free-tier infrastructure.

| Component | Platform |
|---|---|
| Frontend | Netlify |
| Backend | Render |
| PostgreSQL | Neon |
| AI | Google Gemini API |

- Frontend: https://testsmith.netlify.app
- Backend health: https://testsmith-backend.onrender.com/api/health

The frontend communicates with the backend through a Netlify API proxy.

**Budget objective:** ₹0 monthly infrastructure cost. Free-tier services have usage limits, and availability or quotas are not guaranteed. Paid upgrades and automatic paid usage are not part of the deployment strategy.

Render Free instances may sleep after inactivity, resulting in cold-start delays.

## Testing

The project includes automated backend tests covering areas such as:

- Application configuration.
- OpenAPI parsing and validation.
- Structured test case generation.
- HTTP execution and response assertions.
- Target security validation.
- Agent workflow execution.
- Database persistence.
- QA report generation.
- Authentication and authorization.

The backend test suite has passed **184 tests** in local verification.

A local end-to-end test against a public HTTPBin API previously completed with **3/3 test cases passing**, with its report persisted.

Deployed end-to-end verification is the final check before claiming the hosted MVP is fully verified.

## Project Goals

TestSmith was built to explore practical engineering concepts:

- Multi-agent AI orchestration.
- Structured LLM outputs.
- Deterministic API testing.
- OpenAPI specification processing.
- Backend architecture and database persistence.
- Application security and SSRF prevention.
- Full-stack integration.
- Deployment within strict free-tier constraints.

## Current Scope

The initial MVP is a single-owner application. Multi-user accounts, team workspaces, destructive HTTP methods, parameterized paths, background execution, live WebSocket updates, and CI/CD integrations are outside its current scope.

## Future Enhancements

- Parameterized endpoint testing.
- Authentication-aware API testing.
- Regression testing between API versions.
- Background execution and live agent updates.
- Exportable PDF and HTML reports.
- Historical test comparisons.
- CI/CD integration.
- Team workspaces.

---

**Built as a full-stack AI engineering project focused on controlled agent orchestration, deterministic execution, and reliable QA evidence.**
