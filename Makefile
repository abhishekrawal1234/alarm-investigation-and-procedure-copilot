.PHONY: install api ui ingest test

install:
	python -m pip install -r requirements.txt

api:
	python -m uvicorn apps.backend.main:app --reload --port 8000

ui:
	python -m streamlit run apps/frontend/app.py

ingest:
	python -m rag.ingestion.ingest

test:
	python -m pytest tests -v