# Gov Contracting AI - OpenAI Prompt Runner

A minimal script that calls the OpenAI API with a government contracting search prompt (Cisco/Dell, SAM.gov, state portals).

## Setup

1. Python 3.9+
2. Install deps:
```bash
pip install -r requirements.txt
```
3. Export API key:
```bash
export OPENAI_API_KEY=sk-...
```

## Run

Basic:
```bash
python3 search_contracts.py --model gpt-4.1 --temperature 0.2
```

Full example (all states, min items):
```bash
python3 search_contracts.py \
  --model gpt-4.1 \
  --temperature 0.2 \
  --states ALL \
  --lookback-days 30 \
  --min-federal 5 \
  --min-state 10
```

- Use `--system` to add optional system instructions.
- Prefer a browsing-enabled model if available for best results.

## Email Results (optional)

Set SMTP env vars, then pass email flags:
```bash
export SMTP_HOST=smtp.gmail.com
export SMTP_PORT=587
export SMTP_USER=your_email@example.com
export SMTP_PASS=your_app_password
export SMTP_USE_TLS=1

python3 search_contracts.py \
  --model gpt-4.1 \
  --states ALL \
  --email-to recipient@example.com \
  --email-from your_email@example.com \
  --email-subject "Cisco/Dell Gov IT Opportunities"
```

The script will print the output and send the same content as a plain-text email.

## Output

The script prints the model response to stdout. Redirect to a file if needed:
```bash
python3 search_contracts.py > results.md
```

## Schedule (cron or launchd)

Quick daily run at 8:00 AM using cron (macOS/Linux):
```bash
crontab -e
# Add this line (adjust path/envs):
0 8 * * * OPENAI_API_KEY=sk-... SMTP_HOST=smtp.gmail.com SMTP_PORT=587 SMTP_USER=you@gmail.com SMTP_PASS=app_pass SMTP_USE_TLS=1 /Users/jaylonjones/gov-contracting-ai/run_daily.sh >> /Users/jaylonjones/gov-contracting-ai/cron.log 2>&1
```

macOS launchd (survives reboots):
1) Create `~/Library/LaunchAgents/com.govcontractingai.daily.plist` with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.govcontractingai.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/zsh</string>
    <string>-lc</string>
    <string>OPENAI_API_KEY=sk-... SMTP_HOST=smtp.gmail.com SMTP_PORT=587 SMTP_USER=you@gmail.com SMTP_PASS=app_pass SMTP_USE_TLS=1 /Users/jaylonjones/gov-contracting-ai/run_daily.sh</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>8</integer>
    <key>Minute</key><integer>0</integer>
  </dict>
  <key>StandardOutPath</key><string>/Users/jaylonjones/gov-contracting-ai/launchd.out</string>
  <key>StandardErrorPath</key><string>/Users/jaylonjones/gov-contracting-ai/launchd.err</string>
  <key>RunAtLoad</key><true/>
</dict>
 </plist>
```
2) Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.govcontractingai.daily.plist
launchctl start com.govcontractingai.daily
```
