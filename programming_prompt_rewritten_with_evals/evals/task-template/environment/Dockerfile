FROM ghcr.io/astral-sh/uv:0.11.26 AS uv

FROM python:3.12-slim

# Keep in sync with evals/codex-version.txt, evals/claude-version.txt,
# and evals/grok-version.txt (instance start may bake newer values).
ARG CODEX_VERSION=0.149.0
ARG CLAUDE_VERSION=2.1.241
ARG GROK_VERSION=1.0.5
# sha256 of https://x.ai/cli/install.sh (fetched and pinned 2026-12-07).
# The installer is downloaded to a file and verified against this pin before
# it runs as root; an upstream change to the script fails the build instead
# of executing unreviewed code. Re-pin deliberately when bumping GROK_VERSION.
ARG GROK_INSTALL_SHA256=1ae5b99d9e0dd6e32d8ace4fc44508346974c281ad1a53e946b36bccee268619

# uv tool install lands rewardkit here. Judges must call that binary, not
# `uvx --from` at verify time — 100 concurrent trials unpacking uvx saturates
# disk and hits the 180s warmup timeout (scored as a fake no).
ENV PATH="/root/.local/bin:/root/.grok/bin:${PATH}"

COPY --from=uv /uv /uvx /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends nodejs npm git curl procps \
    && npm uninstall --global @openai/codex @anthropic-ai/claude-code >/dev/null 2>&1 || true \
    && npm install --global "@openai/codex@${CODEX_VERSION}" \
    && npm install --global "@anthropic-ai/claude-code@${CLAUDE_VERSION}" \
    && curl -fsSL https://x.ai/cli/install.sh -o /tmp/grok-cli-install.sh \
    && printf '%s  %s\n' "${GROK_INSTALL_SHA256}" /tmp/grok-cli-install.sh | sha256sum -c - \
    && bash /tmp/grok-cli-install.sh "${GROK_VERSION}" \
    && rm -f /tmp/grok-cli-install.sh \
    && ln -sfn /root/.grok/bin/grok /usr/local/bin/grok \
    && uv tool install harbor-rewardkit==0.1.7 \
    && command -v rewardkit \
    && rewardkit --help \
    && codex --version \
    && claude --version \
    && grok --version \
    && git config --system user.email "eval@local" \
    && git config --system user.name "Eval Agent" \
    && rm -rf /root/.agents /root/.codex /root/.claude /etc/codex \
         /root/.grok/skills /root/.grok/installed-plugins /var/lib/apt/lists/* \
    && mkdir -p /root/.grok \
    && : > /root/.grok/auth.json

# Simulated host layout: a cloned repo beside the shared worktree store.
# /app is a symlink so coding-prompt paths (/app/*.py) still resolve.
RUN mkdir -p /Projects/app /Projects/.worktrees \
    && ln -sfn /Projects/app /app
WORKDIR /Projects/app
# Match the native launcher's explicit, nonsecret live-project plan assignment.
# The coding agent and verifier inherit the same path in this trial image.
ENV ACC_WORKFLOW_FILE=/Projects/app/tmp/workflow/benchmark.md
# Fresh trial image starts as a git repo with only an empty initial commit.
# Agents must add a sibling /Projects/.worktrees/app/<dir> worktree (never push).
RUN git init -b master \
    && git commit --allow-empty -m "Initial empty commit"
