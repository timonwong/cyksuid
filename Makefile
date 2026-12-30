.PHONY: build
build:
	unset CYKSUID_DEBUG && uv sync --reinstall-package cyksuid

.PHONY: build-debug
build-debug:
	CYKSUID_DEBUG=1 uv sync --reinstall-package cyksuid

.PHONY: coverage
coverage:
	CYKSUID_DEBUG=1 uv run python -m pytest -v --cov --cov-report=term --cov-report=xml:coverage.xml
	@for f in cyksuid/*.pyx; do \
		echo "Annotating $${f}"; \
		uv run python -m cython --cplus -3 --annotate-coverage=coverage.xml "$${f}"; \
	done

.PHONY: test
test:
	uv run python -m pytest -v

.PHONY: bench
bench:
	uv run python tools/benchmark.py
