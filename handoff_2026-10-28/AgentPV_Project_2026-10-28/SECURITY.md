# Security Policy

AgentPV is a portfolio and demonstration project. It is not intended for
production monitoring without additional security work.

## Secrets

Do not commit local secrets to this repository.

Use `.env.example` as the template and keep real credentials in a local `.env`
file:

```text
DEEPSEEK_API_KEY=your_api_key_here
```

The `.gitignore` file excludes `.env` and other local environment files by
default.

## Reporting Security Issues

If you find a security problem in this repository, open a private issue or
contact the repository owner directly. Do not publish real API keys, tokens, or
private deployment details in public issues.

## Known Demo Limitations

- The Streamlit dashboard has no authentication.
- The local FastAPI services are designed for demo use.
- The project stores alert history in memory.
- External LLM calls depend on the configured API provider and network behavior.

These limitations are acceptable for a portfolio demo, but they would need to be
addressed before production deployment.
