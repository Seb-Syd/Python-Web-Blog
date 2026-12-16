# BUILD STAGE
FROM python:3.14.4-slim-bookworm AS builder 

# Copy UV binary from official image
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /uvx /bin/ 

# sets the working directory inside the container
WORKDIR /app 

# UV Docker optimizations
# precompiles python files to bytecode at buildtime
# uv normally uses hardlinks - files can get lost - this ensures files are actually copied
# tells uv to use python from the base image rather than downloading its own
ENV UV_COMPILE_BYTECODE=1 
ENV UV_LINK_MODE=copy
ENV UV_PYTHON_DOWNLOADS=0 

# Install dependencies first (cached if unchanged)
# copies files from our machine to the container - ./ is the current working directory in the container
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev 

# Copy app code and install project - comes after the dependency installs 
COPY . ./ 
RUN uv sync --locked --no-dev

# PRODUCTION STAGE
FROM python:3.14.4-slim-bookworm

# Patch OS-level security vulnerabilities
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Run as non-root user for security
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Copy app and dependencies from builder stage
COPY --from=builder --chown=appuser:appuser /app /app

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# exec replaces shell so fastapi receives SIGTERM for clean shutdown
CMD ["/bin/sh", "-c", "exec fastapi run --host 0.0.0.0 --port \"$PORT\" --proxy-headers --forwarded-allow-ips '*'"]