.PHONY: dev test fmt data deploy

dev:
	.venv/bin/uvicorn app.main:app --reload --port 8000

test:
	.venv/bin/python -m pytest tests/ -q

data:
	python3 -I tools/convert_who_tables.py
	python3 -I tools/fetch_unicef_stats.py

deploy:
	vercel --prod
