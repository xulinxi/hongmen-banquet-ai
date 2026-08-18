# Cloud deployment

## Recommended: Streamlit Community Cloud

This is the shortest path to a public URL for the course submission. The app
already has a pinned `requirements.txt`, a Streamlit configuration, checked-in
data, and a credential-free offline mode.

### Before deploying

1. Commit and push this project to a public GitHub repository.
2. Confirm that the pushed commit contains `app.py`, `requirements.txt`,
   `data/hongmen.json`, and `.streamlit/config.toml`.
3. Keep `.env` and `.streamlit/secrets.toml` out of Git.

### Create the app

1. Open <https://share.streamlit.io> and connect GitHub.
2. Choose **Create app** and select the repository and branch containing this project.
3. Set the entrypoint to `app.py` when this project is its own repository.
4. If deploying from the existing Zoomcamp repository, use:
   `projects/gpt-work/zoomcamp-llm-2026-project/app.py`.
5. Open **Advanced settings**, select Python 3.12, and paste the non-secret
   settings from `.streamlit/secrets.toml.example`.
6. Deploy and run one complete Act 1 question from the public URL.

### API-key policy

For a public course demo, keep `LLM_PROVIDER = "offline"`. Reviewers can still
choose OpenAI narration and enter their own key in the session-only password
field. This prevents anonymous visitors from spending the project owner's API
credits.

For a controlled or private deployment, add `OPENAI_API_KEY` in Streamlit's
Secrets console—not in GitHub. Root-level Streamlit secrets are exposed to the
app as environment variables.

### What persists

The knowledge base and evaluation artifacts are committed. The SQLite
monitoring database uses `/tmp` on Community Cloud and may reset when the app
restarts; this is acceptable for the course demo. Use a hosted database for
production monitoring.

### Submission evidence

After deployment:

1. Add the public `https://...streamlit.app` URL to the README.
2. Capture one Play screenshot and one Monitoring screenshot.
3. Submit the exact Git commit containing those README updates.
