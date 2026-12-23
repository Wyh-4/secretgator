#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f /.dockerenv ]]; then
  echo "Run this script inside the Linux test container." >&2
  exit 1
fi

# Debian 11's security suite may be retired in disposable test containers.
if grep -q '^ID=debian$' /etc/os-release && grep -q '^VERSION_ID="11"$' /etc/os-release; then
  printf 'deb http://deb.debian.org/debian bullseye main\n' > /etc/apt/sources.list
fi
apt-get update -qq -o APT::Update::Error-Mode=any
apt-get install -y -qq --no-install-recommends libgl1 libglib2.0-0 libgomp1
getconf GNU_LIBC_VERSION
/out/secretgator-backend --help > /tmp/secretgator-help.txt
grep -q 'SecretGator' /tmp/secretgator-help.txt
echo "Packaged backend startup OK"
