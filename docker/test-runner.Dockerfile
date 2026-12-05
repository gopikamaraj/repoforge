# Built and used for the first time in Step 2 (Windows 11 + Docker Desktop). Base pinned by digest
# (the same python:3.12-slim digest as the click task images).
FROM python:3.12-slim@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5
RUN pip install --no-cache-dir pytest==8.3.3
RUN useradd --uid 65534 --no-create-home nobody2 || true
