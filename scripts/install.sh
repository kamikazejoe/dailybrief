#!/usr/bin/env bash
# dailybrief installer — sets up a venv, XDG config, and a launcher script.
#
# Usage: ./scripts/install.sh
# Safe to re-run: existing config/secrets files are never overwritten.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/dailybrief"
BIN_DIR="$HOME/.local/bin"

echo "==> Creating virtualenv at $REPO_DIR/venv"
python3 -m venv "$REPO_DIR/venv"
"$REPO_DIR/venv/bin/pip" install --quiet --upgrade pip
"$REPO_DIR/venv/bin/pip" install --quiet -r "$REPO_DIR/requirements.txt"

echo "==> Setting up config in $CONFIG_DIR"
mkdir -p "$CONFIG_DIR"

if [[ -f "$CONFIG_DIR/config.yaml" ]]; then
    echo "    config.yaml already exists — leaving it alone"
else
    cp "$REPO_DIR/config-sample.yaml" "$CONFIG_DIR/config.yaml"
    echo "    wrote $CONFIG_DIR/config.yaml (edit this to enable plugins)"
fi

if [[ -f "$CONFIG_DIR/secrets.yaml" ]]; then
    echo "    secrets.yaml already exists — leaving it alone"
else
    cp "$REPO_DIR/secrets.yaml.sample" "$CONFIG_DIR/secrets.yaml"
    chmod 600 "$CONFIG_DIR/secrets.yaml"
    echo "    wrote $CONFIG_DIR/secrets.yaml (chmod 600 — fill in your credentials)"
fi

echo "==> Installing launcher to $BIN_DIR/dailybrief"
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/dailybrief" <<EOF
#!/usr/bin/env bash
exec "$REPO_DIR/venv/bin/python3" "$REPO_DIR/dailybrief.py" -c "$CONFIG_DIR/config.yaml" "\$@"
EOF
chmod +x "$BIN_DIR/dailybrief"

echo
echo "Done."
echo "  1. Edit $CONFIG_DIR/config.yaml to enable the plugins you want."
echo "  2. Edit $CONFIG_DIR/secrets.yaml with your credentials/API keys."
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo "  3. Add $BIN_DIR to your PATH, then run: dailybrief"
else
    echo "  3. Run: dailybrief"
fi
echo "  4. Optional: set up the systemd timer — see systemd/README or the project README."
