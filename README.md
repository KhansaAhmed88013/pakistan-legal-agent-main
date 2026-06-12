# ⚖️ Pakistan Legal Advisor Agent

> AI-powered legal advisor for Pakistani citizens — built with LangGraph + Streamlit

## 📌 What It Does

A user describes their legal problem in Urdu, English, or mixed. The agent:

1. **Classifies** the case (family law, criminal, property, consumer rights, labour, cyber crime)
2. **Searches** for relevant Pakistani laws via Tavily web search
3. **Generates** legal advice with PPC sections and practical steps
4. **Quality checks** the advice and retries if score < 7/10
5. **Routes** simple cases to direct advice, complex cases to lawyer referral

## 🔀 Workflow Type: **Iterative + Conditional (Hybrid)**

The agent uses both:
- **Iterative loop** — retries advice generation up to 2 times if quality score < 7
- **Conditional edges** — routes simple cases to END, complex cases to lawyer escalation

## 🧩 LangGraph Features Used

| Feature | Where Used |
|---|---|
| ✅ `TypedDict` State | `AgentState` with 10 fields |
| ✅ Conditional Edges | Route after quality check + after format |
| ✅ Loop / Iterative | Retry up to 2x if quality score < 7 |
| ✅ Tool Use | Tavily web search for Pakistani laws |
| ✅ Memory / Persistence | `MemorySaver` with `thread_id` |
| ✅ Structured Output | `CaseClassification` Pydantic model |
| ✅ Streamlit Interface | `app.py` — full working UI |
| ✅ Meaningful Nodes | 7 nodes, each with distinct purpose |

## 🗂️ Graph Nodes

```
START → classify_case → search_laws → generate_advice → quality_check
                              ↑                              ↓
                        retry_increment ← [score < 7 & retries < 2]
                                                       ↓ [score >= 7]
                                                 format_response
                                                       ↓
                                    [complex?] → escalate → END
                                    [simple?]            → END
```

See the full diagram in [`flowchart/agent_flowchart.png`](flowchart/agent_flowchart.png).

## 🚀 Setup Instructions

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/pakistan-legal-agent
cd pakistan-legal-agent
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Set up API keys
```bash
cp .env.example .env
```

Edit `.env` and add your real keys:
```env
GROQ_API_KEY=your-groq-key-here
TAVILY_API_KEY=your-tavily-key-here
```

> ⚠️ **Never commit your real `.env` file to GitHub!** Only `.env.example` (with placeholder values) should be in the repo.

### 4. Run the Streamlit app
```bash
streamlit run app.py
```

The app opens at **http://localhost:8501**

### 5. Run the Jupyter notebook (optional)
```bash
jupyter notebook agent.ipynb
```

Run all cells. The notebook includes `draw_mermaid_png()` graph visualization.

## 🔑 API Keys Needed

| Key | Where to Get | Cost |
|---|---|---|
| `GROQ_API_KEY` | https://console.groq.com/keys | Free tier available |
| `TAVILY_API_KEY` | https://app.tavily.com | Free tier available |

## 📁 Project Structure

```
pakistan-legal-agent/
├── README.md              # This file
├── agent.ipynb            # Jupyter notebook with graph visualization
├── agent.py               # LangGraph agent (core logic)
├── app.py                 # Streamlit UI
├── requirements.txt       # Python dependencies
├── .env.example           # API key template (safe to commit)
├── .gitignore             # Excludes .env from git
├── flowchart/
│   └── agent_flowchart.png   # Agent workflow diagram
└── slides/
    └── presentation.pdf      # Group presentation (add your file)
```

## 👥 Group Members

- Member 1: [Your Name]
- Member 2: [Your Name]
- Member 3: [Your Name]

## 📚 Legal Resources Referenced

- Muslim Family Laws Ordinance (MFLO) 1961
- Pakistan Penal Code (PPC)
- Transfer of Property Act 1882
- Consumer Protection Act (Provincial)
- Pakistan Electronic Crimes Act (PECA) 2016
- Labour Laws (Industrial Relations Act)
