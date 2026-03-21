PYTHON ?= python3
PIP ?= pip3

.PHONY: setup pipeline dashboard

setup:
	$(PIP) install -r requirements.txt

pipeline:
	$(PYTHON) load_data.py
	$(PYTHON) initial_analysis.py
	$(PYTHON) run_pipeline.py

dashboard:
	STREAMLIT_BROWSER_GATHER_USAGE_STATS=false $(PYTHON) -m streamlit run dashboard.py
