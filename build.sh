#!/usr/bin/env bash
set -euo pipefail

# Install Deno for yt-dlp's YouTube JavaScript challenge solver.
export DENO_INSTALL="$PWD/.deno"
curl -fsSL https://deno.land/install.sh | sh

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
