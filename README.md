# AI Agent Assistant

A smart AI assistant built with LangGraph that can autonomously plan tasks, use tools, and execute multi-step operations.

## Features

- **Tool Use**: Web search, Python code execution, calculator, file read/write
- **Autonomous Planning**: Agent automatically breaks down complex tasks into steps
- **Multi-step Execution**: Agent loops through plan → execute → observe until task is complete
- **Visual Process**: Frontend displays the agent's thinking process, tool calls, and results
- **Conversation Memory**: Maintains context across multiple interactions

## Architecture

```
User Input → Agent (LLM) → Needs Tool?
                ├── Yes → Execute Tool → Back to Agent (loop)
                └── No  → Final Answer
```

## Tech Stack

**Backend:**
- Python + FastAPI
- LangGraph (Agent framework)
- LangChain + DeepSeek API (LLM)
- Tavily / Serper.dev Search (web search, API key required)

**Frontend:**
- React + Vite

## Quick Start

### Prerequisites

- Python 3.9+
- Node.js 18+
- DeepSeek API Key (https://platform.deepseek.com)

### Backend

```bash
cd backend
pip install -r requirements.txt
python main.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000, enter your DeepSeek API Key, and start giving tasks to the Agent.

## Available Tools

| Tool | Description |
|------|-------------|
| `web_search` | Search the internet for real-time information |
| `python_exec` | Execute Python code in a sandboxed environment |
| `calculator` | Evaluate mathematical expressions |
| `file_read` | Read file contents |
| `file_write` | Write content to files |

## Example Tasks

- "Search for the latest news about AI and summarize the top 3 stories"
- "Calculate the factorial of 20 and write the result to a file"
- "Write a Python script that generates a random password and run it"
- "What is the weather like in Tokyo? Compare it with Beijing."

## License

MIT
