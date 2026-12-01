"""Static checks of the packaging files (the image itself was not built here)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _code(name):
    return "\n".join(l.split("#")[0] for l in (ROOT / name).read_text().splitlines())


def test_dockerfile_rules():
    d = (ROOT / "Dockerfile").read_text()
    assert d.startswith("#") and "FROM python:3.11" in d
    assert "config/ci-requirements.txt" in d and "ENV PYTHONPATH" in d
    assert not re.search(r"(?i)password|secret|token|api[_-]?key|AWS_|ARG\s+\w*KEY", _code("Dockerfile"))


def test_compose_is_loopback_only_and_has_no_secrets_or_external_services():
    c = _code("docker-compose.yml")
    assert '"127.0.0.1:8080:8080"' in c
    assert not re.search(r'(?m)^\s*-\s*"?\d+:\d+', c)          # no port published on all interfaces
    assert not re.search(r"(?i)env_file|environment:|password|secret|token|image:", c)
    assert c.count("build: .") == 2


def test_dockerignore_excludes_env_and_keys():
    i = (ROOT / ".dockerignore").read_text().split()
    assert ".env" in i and "*.pem" in i and ".git" in i


def test_web_host_default_is_unchanged():
    import inspect
    from brain_core.web import __main__ as m
    src = inspect.getsource(m)
    assert 'default="127.0.0.1"' in src
