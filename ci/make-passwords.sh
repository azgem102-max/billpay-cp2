#!/usr/bin/env bash
# Makes the two passwords of one pipeline job. They are random, hidden in the log, and gone with the job,
# so the repository never holds a password.
set -euo pipefail
for name in BILLPAY_PASSWORD BILLPAY_TEST_KEY; do
  value=$(openssl rand -hex 16)
  echo "::add-mask::$value"
  echo "$name=$value" >> "$GITHUB_ENV"
done
