# Autonomous B2B Lead Research, ICP Qualification & Outreach Copilot

An agentic AI B2B sales and research copilot powered by **LangGraph (`StateGraph`)**, **Google Gemini (`gemini-3.1-flash-lite-preview`, configurable via `GEMINI_MODEL`)**, **FastAPI**, **Next.js 14 + Tailwind CSS**, and **Supabase (PostgreSQL)**. Given any prospect website URL and your Ideal Customer Profile (ICP), the multi-agent pipeline autonomously crawls the company, audits its tech/SEO stack, looks up recent news, scores ICP fit (`1–100`), identifies 3 evidence-backed pain points, drafts a 3-step multi-channel outreach sequence, and enforces a Human-in-the-Loop (HITL) approval gate before CRM export.

---

## Architecture Diagram (LangGraph `StateGraph`)

```mermaid
flowchart LR
    U["Target URL + ICP Offer"] --> R["research_agent (Gemini + Bound Tools)"]
    R -->|tool_calls &lt; 6 rounds| T["research_tools: fetch_company_website / detect_tech_and_signals / search_recent_company_news"]
    T --> R
    R -->|done researching| D["dossier_agent (Structured CompanyDossier)"]
    D --> S["scoring_agent (Structured IcpScore 1-100 + 3 Pain Points)"]
    S --> O["outreach_agent (Structured 4-Channel Drafts)"]
    O --> DB[("Supabase: leads, agent_runs, outreach_drafts, icp_settings")]
    DB --> HITL["Human Review: Edit / Regenerate / Approve"]
    HITL --> EXP["CSV / JSON CRM Export &amp; Optional Webhook"]
```

---

## How the LangGraph Agent Works

The workflow is modeled as a clean `StateGraph(AgentState)` (`backend/app/agent/graph.py`) with separate agent nodes according to their logical responsibilities:

1. **Phase 1 — Research Loop (`research_agent` ↔ `research_tools`)**
   - Gemini (`gemini-3.1-flash-lite-preview`, configurable via `GEMINI_MODEL`) dynamically decides which tools to invoke and in what order (up to 6 rounds):
     - `fetch_company_website(url)`: SSRF-checked crawl of the homepage and up to 2 subpages (`/about`, `/services`, `/pricing`), extracting cleaned copy, offerings, contacts, and social links while storing raw HTML in a run-scoped cache (`html_ref`).
     - `detect_tech_and_signals(html_ref, headers)`: Deterministic BeautifulSoup/regex audit (zero LLM cost) for CMS/e-commerce platforms (Shopify, WordPress, WooCommerce, Wix, Squarespace, Magento), frameworks (React, Next.js, Vue, Angular), analytics (GA4, GTM, Meta Pixel, Hotjar), chat widgets, and SEO/performance gaps.
     - `search_recent_company_news(company_name)`: Queries **Tavily** first (when `TAVILY_API_KEY` is set), falls back to **DuckDuckGo News**, and finally falls back to **Google News RSS**, tagging signals (`launch`, `hiring`, `expansion`, `funding`).
2. **Phase 2A — Dossier Synthesis (`dossier_agent`)**
   - Converts tool findings into a Pydantic-validated `CompanyDossier` JSON object (with automatic retry on schema validation failure).
3. **Phase 2B — ICP Qualification (`scoring_agent`)**
   - Evaluates the dossier against the user's offer, industries, and notes (`industry_fit /35`, `tech_gap_opportunity /35`, `growth_signals /30`), recalculating the exact sum and enforcing `hot` (`>=70`), `warm` (`40–69`), or `cold` (`<40`) in code.
4. **Phase 3 — Outreach Copywriting & HITL Gate (`outreach_agent`)**
   - Drafts `cold_email` (`<120 words`), `followup_email` (day 3 audit insight), `linkedin_note` (`<200 chars`), and `linkedin_dm`, saving all drafts in `pending_approval` status for human editing, feedback-driven regeneration, approval, and CSV/JSON export.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Agent Orchestration | Python **LangGraph** (`StateGraph`) + **LangChain Google GenAI** |
| LLM | Google Gemini (`gemini-3.1-flash-lite-preview`, configurable via `GEMINI_MODEL`) |
| Validation | Pydantic v2 (`CompanyDossier`, `IcpScore`, `OutreachCampaign`) |
| Web & News Tools | `httpx`, `beautifulsoup4`, `tavily-python`, `duckduckgo-search`, Google News RSS |
| Backend API | **FastAPI** + Server-Sent Events (SSE) |
| Database | **Supabase (PostgreSQL)** (`leads`, `agent_runs`, `outreach_drafts`, `icp_settings`) with local JSON fallback |
| Frontend Studio UI | **Next.js 14** (App Router, TypeScript) + **Tailwind CSS** + `lucide-react` |

---

## Setup Instructions

### 1. Clone & Configure Environment
```bash
git clone https://github.com/Hareshkumaar/autonomous-b2b-lead-outreach-agent_AlchemistDigitalSolution.git
cd autonomous-b2b-lead-outreach-agent_AlchemistDigitalSolution
cp .env.example .env
```
Fill in `.env`:
| Variable | Required | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `GEMINI_MODEL` | No | Gemini model override (default `gemini-3.1-flash-lite-preview`) |
| `SUPABASE_URL` | Yes (for Supabase) | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes (for Supabase) | Server-only Supabase service role key |
| `TAVILY_API_KEY` | No | Enhanced news search (falls back to DuckDuckGo & Google News RSS) |
| `WEBHOOK_URL` | No | Receives approved campaigns via `POST` |

### 2. Create Supabase Tables
Open your Supabase SQL Editor and run [`supabase/schema.sql`](./supabase/schema.sql).

### 3. Run the LangGraph + FastAPI Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 4. Run the Next.js Agent Studio Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:3002**.

---

## Sample Lead Dossier & ICP Qualification JSON (Live Run Output)
```json
{
  "company_name": "Alchemist Digital",
  "url": "https://alchemistdigital.ai/",
  "icp_offer": "ai automation and app devlopment",
  "fit_score": 68,
  "fit_label": "warm",
  "score_breakdown": {
    "industry_fit": {
      "max": 35,
      "score": 26,
      "reason": "They are a B2B AI software company, making them a highly relevant partner for AI automation and app development services."
    },
    "tech_gap_opportunity": {
      "max": 35,
      "score": 23,
      "reason": "Missing chat widget (+8), three identified SEO gaps (+9), and lack of a defined CMS platform (+6) provide clear technical optimization opportunities."
    },
    "growth_signals": {
      "max": 30,
      "score": 19,
      "reason": "They have a clear commercial offering and active product positioning, though no recent external news signals were identified."
    }
  },
  "pain_points": [
    {
      "title": "Missing Conversational AI Interface",
      "evidence": "The site lacks a chat widget, despite the company offering 'Google patent-backed chatbot tools' as a core service.",
      "impact": "Missed opportunity to demonstrate their own AI capabilities to visitors and capture leads in real-time."
    },
    {
      "title": "Critical SEO Metadata Deficiencies",
      "evidence": "The site is missing H1 tags, Open Graph tags, and canonical link tags.",
      "impact": "Poor search engine indexing and suboptimal social media sharing performance, which directly contradicts their value proposition as an SEO optimization platform."
    },
    {
      "title": "Lack of Platform Infrastructure Clarity",
      "evidence": "The site architecture does not utilize a standard CMS, relying on a custom React/Tailwind build without clear backend integration.",
      "impact": "Increased maintenance overhead and difficulty in scaling content operations without dedicated app development support."
    }
  ],
  "pitch_angle": "Since Alchemist Digital specializes in AI-driven SEO, it is a missed opportunity that your own site lacks basic technical SEO tags and a conversational AI interface. I can help you automate your lead capture and resolve these technical gaps to better align your digital presence with the high-level AI services you provide.",
  "dossier": {
    "url": "https://alchemistdigital.ai/",
    "company_name": "Alchemist Digital",
    "data_quality": "full",
    "summary": "Alchemist Digital is an AI-powered content strategy and SEO optimization platform that utilizes patent-backed algorithms and semantic intelligence to transform raw text into strategic, revenue-generating content.",
    "offerings": [
      "AI-powered content strategy",
      "SEO optimization",
      "Content quality analysis",
      "Google patent-backed chatbot tools"
    ],
    "tech_stack": {
      "platform": null,
      "frameworks": ["React", "Tailwind CSS"],
      "analytics": ["Google Tag Manager", "Google Analytics"],
      "chat_widget": null
    },
    "seo_gaps": [
      "No H1 tag on home page",
      "Missing Open Graph tags",
      "Missing canonical link tag"
    ],
    "news_signals": []
  }
}
```

## Sample Multi-Channel Outreach JSON (Live Run Output)
```json
[
  {
    "channel": "cold_email",
    "subject": "Technical SEO and site performance for Alchemist Digital",
    "body": "Hi there, I have been following Alchemist Digital’s work in AI-driven SEO. Given your expertise, I was surprised to find your site missing critical technical SEO elements like H1, Open Graph, and canonical tags. These gaps likely hinder your search visibility and site speed. Furthermore, as you offer patent-backed chatbot tools, your site is missing a major opportunity to showcase that tech with a conversational interface. I specialize in AI automation and technical optimization and could help you bridge these gaps to better reflect your own service standards. Would you be open to a brief chat about aligning your site’s performance with your AI capabilities?",
    "status": "approved",
    "version": 2,
    "feedback": "Focus on SEO speed"
  },
  {
    "channel": "followup_email",
    "subject": "Re: Alchemist Digital / Technical SEO alignment",
    "body": "Following up on my note from earlier this week. Beyond the SEO and chat interface gaps, I also noticed your site relies on a custom React/Tailwind build without a standard CMS. This likely adds significant overhead to your content operations. I help teams streamline these workflows through custom app development. Do you have 10 minutes later this week to discuss if this is a priority for your team?",
    "status": "approved",
    "version": 1
  },
  {
    "channel": "linkedin_note",
    "subject": "",
    "body": "Hi, I'm a fan of Alchemist Digital's work in AI-driven SEO. I noticed a few technical opportunities on your site that align with my work in AI automation and would love to connect.",
    "status": "approved",
    "version": 1
  },
  {
    "channel": "linkedin_dm",
    "subject": "",
    "body": "Thanks for connecting! I've been looking at your site and noticed a few technical gaps in SEO and lead capture that seem at odds with the high-level AI services you offer. Open to a quick chat?",
    "status": "approved",
    "version": 1
  }
]
```

## Screenshots

### 1. Studio Home & Recent Leads
![Lead Copilot Home](docs/screenshots/home.png)

### 2. Target URL & Saved ICP Offer Form
![New Research Form](docs/screenshots/new_research.png)

### 3. Live Step-by-Step Agent Execution Timeline
![Live Agent Reasoning Timeline](docs/screenshots/timeline.png)

### 4. Lead Dossier, ICP Fit Breakdown & Top 3 Pain Points
![Lead Dossier Overview](docs/screenshots/dossier.jpg)

### 5. Editable Outreach Drafts & Feedback Rewrite (Cold Email)
![Cold Email Outreach Draft](docs/screenshots/outreach_cold_email.png)

### 6. Multi-Channel LinkedIn Connection Note Draft
![LinkedIn Note Outreach Draft](docs/screenshots/outreach_linkedin.png)

### 7. Human-in-the-Loop Approval & CSV/JSON Export
![Approve and Export](docs/screenshots/approve_export.png)

### 8. Persisted Lead History (Supabase)
![Lead History](docs/screenshots/history.png)

## Live Deployment
- **Live App (Vercel)**: https://frontend-lyart-two-35.vercel.app
- **Backend API (Railway)**: https://charismatic-flow-production-eb7d71aa.up.railway.app
- **Repository (GitHub)**: https://github.com/Hareshkumaar/autonomous-b2b-lead-outreach-agent_AlchemistDigitalSolution
