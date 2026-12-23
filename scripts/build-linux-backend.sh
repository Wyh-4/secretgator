#!/usr/bin/env bash
set -euo pipefail

# Run only in the Debian 11 build container used by the release workflow.
if [[ ! -f /.dockerenv || "$(getconf GNU_LIBC_VERSION)" != "glibc 2.31" ]]; then
  echo "Run this script in python:3.12-slim-bullseye (glibc 2.31)." >&2
  exit 1
fi

source_dir="${1:-/src}"
output_dir="${2:-/out}"
work_dir="$(mktemp -d /tmp/secretgator-build.XXXXXX)"
mkdir -p "$work_dir/backend" "$work_dir/scripts" "$output_dir"
cp -R "$source_dir/backend/app" "$work_dir/backend/app"
cp "$source_dir/backend/secretgator-backend.spec" "$source_dir/backend/requirements.txt" "$work_dir/backend/"
cp "$source_dir/scripts/pyi_runtime_stdio.py" "$work_dir/scripts/"

# Bullseye's security suite has been retired. Use the release suite for
# these build-only OS packages in the disposable container.
printf 'deb https://deb.debian.org/debian bullseye main\n' > /etc/apt/sources.list
apt-get update -qq -o APT::Update::Error-Mode=any
apt-get install -y -qq --no-install-recommends binutils libgl1 libglib2.0-0 libgomp1
python -m pip install --disable-pip-version-check --quiet --timeout 180 --retries 5 -r "$work_dir/backend/requirements.txt"
# rapidocr-onnxruntime pulls opencv-python (GUI build), which needs Qt5/X11 that the
# slim container lacks. The backend is headless, so swap in opencv-python-headless.
python -m pip uninstall -y opencv-python opencv-python-headless
python -m pip install --disable-pip-version-check --quiet --timeout 180 --retries 5 opencv-python-headless
python -c 'import rapidocr_onnxruntime; print("RapidOCR import OK")'
python -m PyInstaller "$work_dir/backend/secretgator-backend.spec" --noconfirm \
  --log-level WARN --distpath "$work_dir/dist" --workpath "$work_dir/build"
python "$source_dir/scripts/check-linux-glibc.py" "$work_dir/dist/secretgator-backend"
cp "$work_dir/dist/secretgator-backend" "$output_dir/secretgator-backend"
