#!/bin/zsh

# Simple daily runner for Gov Contracting AI search + email.
# Expects OPENAI_API_KEY and SMTP_* env vars already exported in the shell that runs this script.
# Edit the variables below as needed.

MODEL="gpt-4.1"
STATES="ALL"
LOOKBACK_DAYS="30"
MIN_FEDERAL="5"
MIN_STATE="10"
EMAIL_TO="contact@tridacsolutions.com"
EMAIL_FROM="jayyjones2123@gmail.com"
EMAIL_SUBJECT="Cisco/Dell Gov IT Opportunities"
EMAIL_FORMAT="html"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="python3"

${PYTHON_BIN} "${SCRIPT_DIR}/search_contracts.py" \
  --model "${MODEL}" \
  --states "${STATES}" \
  --lookback-days "${LOOKBACK_DAYS}" \
  --min-federal "${MIN_FEDERAL}" \
  --min-state "${MIN_STATE}" \
  --email-to "${EMAIL_TO}" \
  --email-from "${EMAIL_FROM}" \
  --email-subject "${EMAIL_SUBJECT}" \
  --email-format "${EMAIL_FORMAT}"
