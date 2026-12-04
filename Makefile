.PHONY: dev test data migrate deploy

dev:                    ## Chạy trên máy, SQLite, tự nạp lại khi sửa file
	.venv/bin/uvicorn app.main:app --reload --port 8000

test:
	.venv/bin/python -m pytest tests/ -q

data:                   ## Sinh lại dữ liệu tham chiếu (chạy offline, hiếm khi cần)
	python3 -I tools/convert_who_tables.py
	python3 -I tools/fetch_unicef_stats.py
	python3 -I tools/fetch_vaccine_impact.py
	python3 -I tools/build_normal_ranges.py

migrate:                ## Nâng cấp cấu trúc bảng. CHẠY TRƯỚC KHI PUSH.
	.venv/bin/alembic upgrade head
	.venv/bin/alembic current

deploy:                 ## Push lên main là Vercel tự deploy; lệnh này để deploy tay
	vercel deploy --prod
