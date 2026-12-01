# Local/on-prem image: runs the G9 web app or the test suite. No secrets, no external services.
# Not built or run by the author of this file (no container runtime was available): see docs/DOCKER.md.
FROM python:3.11-slim
WORKDIR /app
COPY config/ci-requirements.txt config/ci-requirements.txt
RUN python -m pip install --no-cache-dir -r config/ci-requirements.txt
COPY . .
ENV PYTHONPATH=/app/packages/brain-core PYTHONUNBUFFERED=1
# Inside the container the app listens on 0.0.0.0; compose publishes it to host loopback only.
CMD ["python", "-m", "brain_core.web", "--host", "0.0.0.0", "--port", "8080"]
