# Docker / on-prem packaging (branch feat/docker)

Files: `Dockerfile`, `docker-compose.yml`, `.dockerignore`. Python 3.11, dependencies from `config/ci-requirements.txt` (the pinned CI set).

- Web app: `docker compose up web`, then open http://127.0.0.1:8080 (published to host loopback only; the app has no login and no TLS).
- Tests: `docker compose --profile test run --rm tests` runs the web, front-end and plan-lab tests.
- New opt-in flag `python -m brain_core.web --host` (default stays 127.0.0.1). The container passes 0.0.0.0 inside the container only.
- No secrets, no env files, no external services, no network calls at runtime.

NOT MEASURED: the image was not built and the compose file was not run. No container runtime (docker/podman) was available where this was written.
What was checked: tests/test_docker_files.py parses the files and asserts the no-secrets, loopback-only and pinned-requirements rules; the `--host`
default is unchanged (test). Node is not in the image, so the JS unit-test file test is skipped there (it skips when node is missing).
