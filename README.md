# Twiggy Genie
Run: `pip install -r requirements.txt && LLM_API_KEY=1aegreNWUsOK2TXB4bhsWGdyb3FY1C0QaMWlhb0Sfqbvte06Uu7I uvicorn app:app` (Groq by default; set LLM_BASE_URL and LLM_MODEL for others).
Test token: `curl -X POST localhost:8000/api/eval/token -H 'content-type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}'`
MCP: `npx @modelcontextprotocol/inspector`, Streamable HTTP, URL `/mcp`, header `Authorization: Bearer <token>`.
Tests: `pytest`. Evals: with the server running, `python evals.py`. `IGNORE_HOURS=1` ignores opening hours (demo only).
## Eval results
Not run yet.
