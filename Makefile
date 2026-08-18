.PHONY: ingest run test evaluate evaluate-rag evaluate-llm check docker

ingest:
	python -m ingestion.ingest

run: ingest
	streamlit run app.py

test: ingest
	pytest -q

evaluate: ingest
	python -m evaluation.evaluate_retrieval

evaluate-rag: ingest
	python -m evaluation.evaluate_rag --provider offline

evaluate-llm: ingest
	python -m evaluation.evaluate_rag --provider openai

check: test evaluate evaluate-rag

docker:
	docker compose up --build
