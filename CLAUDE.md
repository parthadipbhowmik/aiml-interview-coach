# CLAUDE.md: AI/ML Interview Prep Assistant
## What we're building
A small FastAPI app that runs mock AI/ML interviews and scores answers against a
rubric. Favour clarity over cleverness.
## Stack
- Python 3.11+, FastAPI (uvicorn), Pydantic v2
- Data: plain JSON files in data/, no database
- Scoring: offline mock, or the OpenAI API when a key is set
## Conventions

- Type-hint everything; keep functions small and named for what they do.
- All LLM prompts live as named constants in scoring.py, never inline.
- Load the rubric from data/rubric.md; don't duplicate its text in code.
## Guardrails for you, the agent
- Show me the plan before large changes, and the diff before applying.
- Build in small steps: one feature -> run it -> test it -> commit.
- Never commit .env or any secret.
## How to run
uvicorn app.main:app --reload # open http://127.0.0.1:8000/docs
pytest -q
