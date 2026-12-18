#!/bin/sh
# ani-api — Wispbyte startup from GitHub.
# Every restart pulls the latest main from GitHub, installs deps, then
# execs the always-on server. Vercel ignores this file.
set -eu

REPO_URL="${ANI_API_REPO:-https://github.com/ahmedio3/ani-api.git}"
BRANCH="${ANI_API_BRANCH:-main}"

# Run from the directory this script lives in (the server root).
cd "$(dirname "$0")"

if [ -d .git ]; then
    echo "[start] updating from GitHub ($BRANCH)..."
    git fetch --depth 1 origin "$BRANCH"
    git reset --hard "origin/$BRANCH"
else
    echo "[start] first run: cloning $REPO_URL ..."
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "$TMP_DIR"' EXIT INT TERM
    git clone --depth 1 --branch "$BRANCH" "$REPO_URL" "$TMP_DIR/repo"
    # Move everything (including .git) into the server root, replacing
    # any stale copies, so later restarts take the git-pull path above.
    # Skip start.sh itself: overwriting the running script mid-execution
    # can confuse the shell; the uploaded copy is identical anyway.
    (cd "$TMP_DIR/repo" && tar cf - --exclude=./start.sh .) | tar xf -
    rm -rf "$TMP_DIR"
    trap - EXIT INT TERM
fi

PYTHON="$(command -v python || command -v python3)"
echo "[start] installing dependencies with $PYTHON ..."
"$PYTHON" -m pip install --no-cache-dir -r requirements.txt \
    || "$PYTHON" -m pip install --no-cache-dir --break-system-packages -r requirements.txt

echo "[start] launching server..."
exec "$PYTHON" server.py
