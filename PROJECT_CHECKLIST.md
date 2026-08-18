# LLM Zoomcamp project checklist

This checklist maps the repository to the public DataTalksClub rubric. The
source of truth is the current cohort's course-platform review form if it
differs from the public pages.

Official sources:

- [LLM Zoomcamp project rubric](https://github.com/DataTalksClub/llm-zoomcamp/blob/main/project.md)
- [LLM Zoomcamp project documentation](https://datatalks.club/docs/courses/llm-zoomcamp/project/)

## Scored criteria

- [x] **Problem description — 2/2.** The user, studio use case, spoiler problem,
  and role-aware objective are explained in `README.md`.
- [x] **Retrieval flow — 2/2.** `rag.py` filters the corpus by role and act,
  retrieves permitted evidence, constructs the prompt, calls the selected
  answer provider, and applies a post-generation spoiler guard.
- [x] **Retrieval evaluation — 2/2.** `evaluation/ground_truth.json` contains 29
  cases. `evaluation/retrieval_results.json` compares BM25, TF-IDF, hybrid,
  hybrid + reranking, and hybrid + reranking + rewriting. The best measured MRR
  method is the application default.
- [x] **LLM evaluation — 2/2.** `evaluation/rag_ground_truth.json` contains 12
  end-to-end cases. `evaluation/rag_results_openai.json` records a fail-fast
  live OpenAI comparison of concise and immersive prompts. The selected
  immersive prompt is the UI default.
- [x] **Interface — 2/2.** `app.py` provides a bilingual Streamlit UI with Play,
  Compare roles, Monitoring, and How it works views.
- [x] **Ingestion pipeline — 2/2.** `ingestion/ingest.py` validates raw records,
  writes the application snapshot, and optionally performs a replace-safe dlt
  load into DuckDB.
- [x] **Monitoring — 2/2.** `monitoring.py` records questions, latency, provider,
  retrieval method, spoiler blocks, and feedback in SQLite. The UI contains six
  charts and accepts explicit player feedback.
- [x] **Containerization — 2/2.** `Dockerfile` packages the application and runs
  ingestion; `docker-compose.yml` supplies the complete application service and
  persistent local monitoring volume.
- [x] **Reproducibility — 2/2.** The raw and processed data, ground truth,
  measured results, pinned dependency versions, tests, Docker files, `.env`
  template, and run instructions are checked in.

Core evidence: **18/18 points claimed**.

## Best practices and bonus

- [ ] **Hybrid search — +0/+1, reviewer-dependent.** BM25 and sparse TF-IDF
  scores are fused and evaluated, but this point should be claimed only if the
  reviewer accepts TF-IDF as vector search under the active rubric.
- [x] **Document reranking — +1.** Implemented, evaluated, and used by default.
- [x] **Query rewriting — +1.** Implemented and evaluated.
- [ ] **Cloud deployment — +0/+2.** `DEPLOYMENT.md` is ready, but these points
  should be claimed only after a working public URL is added to `README.md`.
- [ ] **Discretionary bonus — up to +3.** Role/act authorization, spoiler
  defense, bilingual UI, counterfactual endings, and original visual design are
  available for the reviewer to assess; no self-awarded score is assumed.

Current evidence-backed claim: **20 points before deployment and discretionary
bonus points**; **21** if the reviewer awards the hybrid-search point.

## Reproduction commands

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ingestion.ingest --with-dlt
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_rag --provider offline
pytest -q
streamlit run app.py
```

Optional live-model evidence:

```bash
cp .env.example .env
# Set OPENAI_API_KEY and LLM_PROVIDER=openai in the ignored .env file.
make evaluate-llm
```

## Before submitting

- [x] No real API key, `.env`, database, cache, or private research note is tracked.
- [x] The checked-in knowledge-base snapshot matches all 39 raw records.
- [x] Retrieval and end-to-end result artifacts are present.
- [x] English and Chinese screenshots match the current application.
- [x] Local tests and static checks pass.
- [ ] Start Docker Desktop and run `docker compose build` for a final local image check.
- [ ] Prefer a standalone public repository, or make the nested project path explicit in the submission.
- [ ] Commit and push the exact version being submitted.
- [ ] Add the deployed URL only if cloud deployment is completed and verified.
- [ ] Submit the exact commit hash and complete the required peer reviews.
