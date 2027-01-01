# Repository-root gate (CI-CD-STANDARD §1 and §9, CODE-QUALITY-STANDARD §2).
#
# The Python project lives in pipeline/ and the Swift package in
# ios/PlantingCore/ (docs/adr/0012-nested-pipeline-and-ios-layout.md), so this
# Makefile exposes the pipeline's gates from the repository root. CI's
# `verify` job runs `make verify` and nothing else for stages 1-5, so a green
# `make verify` locally is the same claim as a green `verify` check.
#
# Needs: uv >= 0.11, gitleaks 8.30.1, osv-scanner 2.x on PATH, and Go for the
# greenlight gate (it builds its pinned scanner into build/tools/bin; without
# Go it prints SKIPPED and verify's last line says it did not pass). CI
# installs the pinned binaries itself (.github/workflows/ci.yml).
#
# No recipe here pipes one command into another: macOS ships GNU Make 3.81,
# which ignores .SHELLFLAGS, so a pipe could hide a failing command. Each line
# is one command, and make stops at the first non-zero exit.

PIPELINE := pipeline
UV_RUN := uv run --frozen
SEMGREP_VERSION := 1.166.0
# One scratch directory per `make` run; each target writes under its own
# subdirectory, so nothing lands inside the checkout.
TMP := $(shell mktemp -d 2>/dev/null || mktemp -d -t cfpa)

.PHONY: verify sync format lint typecheck test smoke build audit sast secrets hygiene appstore greenlight import-tn-csv freshness pushlambda pushinfra

# Stage order per CI-CD-STANDARD §1: format, lint, type, test, security.
verify: sync format lint typecheck test smoke build audit sast secrets hygiene appstore greenlight pushlambda
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_greenlight.py --summary $(TMP)/greenlight/status

# CQ-09: `uv lock --check` first. `--frozen` installs from uv.lock without
# reading pyproject.toml, so it cannot notice drift, and a bare `uv run`
# would relock silently before the check could see it.
sync:
	cd $(PIPELINE) && uv lock --check
	cd $(PIPELINE) && uv sync --frozen

format:
	cd $(PIPELINE) && $(UV_RUN) ruff format --check .
	cd $(PIPELINE) && $(UV_RUN) ruff format --check --config pyproject.toml ../scripts

lint:
	cd $(PIPELINE) && $(UV_RUN) ruff check .
	cd $(PIPELINE) && $(UV_RUN) ruff check --config pyproject.toml ../scripts

typecheck:
	cd $(PIPELINE) && $(UV_RUN) mypy --strict src
	cd $(PIPELINE) && $(UV_RUN) mypy --strict ../scripts

# Tennessee by hand (DECISIONS 0061): load TWRA's downloadable CSV into
# pipeline/data/states/tn.json while tn.gov refuses the automated read.
#   make import-tn-csv CSV="$HOME/Downloads/Trout Fishing and Stockings in Tennessee.csv"
# DOWNLOADED_AT=2026-11-07 (or 2026-11-07T11:23-08:00) overrides the file's
# modification time as the download time. Then (0061 addendum 2026-11-10):
# make lint test; git add pipeline/data/states/tn.json; commit; git push
# origin HEAD:main. The data file goes straight to main; code still goes
# through a pull request.
import-tn-csv:
	test -n "$(CSV)"
	$(UV_RUN) --project $(PIPELINE) python -I -m cfpa.import_tn_csv "$(CSV)" --states-dir $(PIPELINE)/data/states $(if $(DOWNLOADED_AT),--downloaded-at "$(DOWNLOADED_AT)")

# Branch coverage floor lives in pipeline/pyproject.toml ([tool.coverage.report]).
# --durations=15 prints the slowest tests at the end: CI's verify job is this
# suite plus about 20 seconds, and the 2026-11-10 timeouts were diagnosed by
# timing a cancelled run's log by hand (.github/workflows/ci.yml, verify).
test:
	cd $(PIPELINE) && $(UV_RUN) pytest --cov=src --cov-branch --cov-report=term --durations=15

# The offline end-to-end run: fixture -> history -> schema-validated
# snapshot -> site, with no network and nothing written inside the repo. The
# other states read their fixtures (DECISIONS 0025, 0034), all real data.
# The alias table starts as a copy of the committed one, so the coverage line
# reports the names the fixture shares with real state ("names matched 37/37")
# instead of "0/37", which an empty table would print by construction.
smoke:
	mkdir -p $(TMP)/smoke
	cp $(PIPELINE)/data/aliases.json $(TMP)/smoke/aliases.json
	cd $(PIPELINE) && $(UV_RUN) cfpa \
		--fixture tests/fixtures/schedule-fresh-2026-09-13.html \
		--fixture-fetched-at 2026-09-13T12:00:00Z \
		--run-today 2026-09-13 \
		--history $(TMP)/smoke/history.json \
		--aliases $(TMP)/smoke/aliases.json \
		--source-log $(TMP)/smoke/source_log.json \
		--site-out $(TMP)/smoke/site \
		--states-dir $(TMP)/smoke/states \
		--states-fixtures tests/fixtures/states \
		--states TN,MA,MI,NY
	test -f $(TMP)/smoke/site/index.html
	test -f $(TMP)/smoke/site/snapshot/v2.json
	test -f $(TMP)/smoke/site/tn/index.html
	test -f $(TMP)/smoke/site/states/index.html

# CQ-10: the wheel builds, and the site templates ship inside it.
build:
	cd $(PIPELINE) && uv build --wheel --out-dir $(TMP)/dist
	cd $(PIPELINE) && $(UV_RUN) python -c "import sys, zipfile, glob; n = zipfile.ZipFile(glob.glob(sys.argv[1] + '/*.whl')[0]).namelist(); sys.exit(0 if 'cfpa/templates/base.html.jinja' in n else 'wheel is missing cfpa/templates')" $(TMP)/dist

# SEC-11 / SEC-13: every locked package, dev group included, audited from the
# lockfile itself. --strict fails on a package pip-audit could not check,
# rather than skipping it.
# GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940 (2027-01-01): Pillow <= 13.0.0 ImageMath
# overflow has no patched release on PyPI yet (13.0.0 is latest), and cfpa never
# imports PIL.ImageMath (see pipeline/vex.cdx.json and pipeline/osv-scanner.toml).
audit:
	cd $(PIPELINE) && uv export --frozen --no-emit-project --format requirements-txt --quiet --output-file $(TMP)/audit/requirements.txt
	cd $(PIPELINE) && $(UV_RUN) pip-audit --strict --require-hashes --disable-pip --ignore-vuln GHSA-rr9w-vmjp-9cg9 -r $(TMP)/audit/requirements.txt
	osv-scanner scan --config $(PIPELINE)/osv-scanner.toml --lockfile $(PIPELINE)/uv.lock

# SEC-07: pinned scanner, pinned ruleset, --error so a finding fails the run.
# --python pins the interpreter uvx builds the tool environment with. Left to
# itself uvx picked a Python for which it built semgrep from the sdist, and
# that build has no semgrep-core binary, so the scan could not start.
sast:
	uvx --python 3.12 --from semgrep==$(SEMGREP_VERSION) semgrep scan --config p/python --error --metrics=off --quiet $(PIPELINE)/src scripts

# SEC-18: the working tree and the full commit history, redacted, no mute.
secrets:
	gitleaks dir . --no-banner --redact --exit-code 1
	gitleaks git . --no-banner --redact --exit-code 1

# CQ-34, CQ-35, IR-15. The self-test runs first so a check that no longer
# matches anything cannot report a clean tree.
hygiene:
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_hygiene.py --self-test
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_hygiene.py

# The iOS app's App Store readiness: versions, device family, team, export
# compliance, privacy manifests against the APIs the code calls, no
# third-party modules, and a complete opaque icon set. Plain file reads, so it
# runs on Linux CI without Xcode. The release workflow runs the same script
# with --release-tag. Self-test first, as for hygiene.
appstore:
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_app_store.py --self-test
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_app_store.py

# App Store and Google Play rejection risks, by Greenlight, a pinned third-party
# scanner built into build/tools/bin (the pin and the reasons are in the
# script's header). Fails on any CRITICAL or HIGH finding. Self-test first, as
# for hygiene; the negative controls that seed a violation are in
# pipeline/tests/test_check_greenlight.py.
greenlight:
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_greenlight.py --self-test
	cd $(PIPELINE) && $(UV_RUN) python ../scripts/check_greenlight.py --status-file $(TMP)/greenlight/status

# The web push service's own tests (DECISIONS 0069, infra/web-push/lambda):
# node's built-in runner against the handler with an in-memory store and a
# stand-in sender, so they need no npm install and no AWS. node is already a
# requirement of the test stage (the GA4 tag runs under it).
pushlambda:
	node --test infra/web-push/lambda/handler.test.mjs infra/web-push/lambda/validate.test.mjs

# The web push Terraform (infra/web-push) parses and is internally
# consistent. Not part of `verify`: it needs terraform and a provider
# download. It never plans or applies anything: -backend=false reads no
# state and touches no account.
pushinfra:
	terraform -chdir=infra/web-push init -backend=false -input=false -no-color
	terraform -chdir=infra/web-push validate -no-color
	terraform -chdir=infra/web-push fmt -check -recursive

# The freshness watchdog (DECISIONS 0065): every live state's last
# successful read, from the committed pipeline/data/states/<code>.json, must
# be younger than its allowance (7 days unless the state's module says
# otherwise). Not part of `verify`: it measures the agencies' feeds, not this
# code, and a stuck feed must never block a merge. publish.yml runs it as
# its own job after the data commit, so a stuck state is a red job on main.
freshness:
	cd $(PIPELINE) && $(UV_RUN) python -m cfpa.freshness
