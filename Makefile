PYTHON ?= python3

.PHONY: install test demo serve assets clean

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	PYTHONPATH=src $(PYTHON) -m pytest -v

demo:
	PYTHONPATH=src $(PYTHON) -m coldpilot demo

serve:
	PYTHONPATH=src $(PYTHON) -m coldpilot serve --port 8765

assets:
	PYTHONPATH=src $(PYTHON) scripts/generate_assets.py

clean:
	rm -rf build dist *.egg-info .pytest_cache *.db *.db-shm *.db-wal exports
	find . -type d -name __pycache__ -exec rm -rf {} +
