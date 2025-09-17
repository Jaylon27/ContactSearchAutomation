"""
Run a targeted prompt to the OpenAI API to search for Cisco and Dell-related
government contracts (federal/state) per the provided instructions.

Usage:
  python3 search_contracts.py \
    --model gpt-4.1 \
    --temperature 0.2 \
    --states ALL \
    --lookback-days 30 \
    --min-federal 5 \
    --min-state 5 \
    --email-to you@example.com \
    --email-from bot@example.com \
    --email-subject "Gov IT Opportunities" \
    --email-format html

Environment variables:
  OPENAI_API_KEY   Your OpenAI API key
  SMTP_HOST        SMTP server hostname (e.g. smtp.gmail.com)
  SMTP_PORT        SMTP server port (e.g. 587)
  SMTP_USER        SMTP username (email address)
  SMTP_PASS        SMTP password or app password
  SMTP_USE_TLS     "1" to use STARTTLS (recommended for 587)

Notes:
  - You can override the model with --model. If you have access to a
    browsing-enabled or enterprise web-search model in your org, pass it via
    --model to leverage that capability.
"""

import argparse
import os
import re
import sys
from typing import Optional, List
from datetime import datetime, timezone
import smtplib
from email.message import EmailMessage

try:
    from openai import OpenAI
except Exception as import_error:  # pragma: no cover
    print("Missing dependency: openai. Install with `pip install -r requirements.txt`.")
    raise import_error


DEFAULT_MODEL = "gpt-5"


def build_prompt(selected_states: List[str], lookback_days: int, min_federal: int, min_state: int, all_states: bool) -> str:
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d %Z")
    states_str = ", ".join(selected_states)

    state_scope = (
        "- Search state procurement portals across ALL U.S. states and the District of Columbia.\n"
        if all_states
        else f"- Search state procurement portals across these states: {states_str}.\n"
    )

    spread_clause = (
        "- Provide a reasonable national spread across multiple states; if one region is overrepresented, diversify.\n"
        if all_states
        else "- Provide a reasonable spread across the requested states (if none in a state, explicitly say 'none found').\n"
    )

    return (
        "You are a government contractor who specializes in supplying IT equipment and support. "
        "You have partnerships with Cisco and Dell. Using live web sources, identify Cisco- and Dell-related "
        "government contracts in the United States that are CURRENTLY OPEN as of "
        f"{today_str}. Only include items that are open for response (future due date) or explicitly marked active.\n\n"
        "Federal requirements:\n"
        "- Search on SAM.gov (Contract Opportunities).\n"
        "- Filter by notice types: Sources Sought and Solicitation (RFP).\n"
        f"- Prefer notices posted within the last {lookback_days} days.\n"
        f"- Return at least {min_federal} individual federal listings.\n\n"
        "State requirements:\n"
        f"{state_scope}"
        "- Prefer open solicitations with Cisco or Dell keywords.\n"
        f"{spread_clause}\n"
        "STRICT link rule:\n"
        "- Provide DIRECT LINKS to the individual listing/detail pages (not generic portal home/search pages).\n"
        "- If you cannot verify an individual listing link for a candidate, skip it rather than outputting a portal search link.\n\n"
        "Output format (concise list):\n"
        "- Title — Agency — Notice Type — Due Date (YYYY-MM-DD) — Link\n"
        "- Group results under 'Federal (SAM.gov)' and 'State'.\n"
        "- End with: 'Counts — Federal: N, State: M'.\n"
        "- Do NOT include outdated or fabricated examples.\n"
    )


def create_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY is not set. Export it and retry.")
        sys.exit(1)
    return OpenAI()


def markdownish_to_html(text: str) -> str:
    """Convert a simple markdown-like list into readable HTML with bold and links.
    This is intentionally lightweight; it handles headings, numbered items,
    **bold**, and [text](url) links.
    """
    def replace_links(line: str) -> str:
        return re.sub(r"\[(?P<text>[^\]]+)\]\((?P<url>https?://[^)]+)\)", r'<a href="\g<url>">\g<text></a>', line)

    def replace_bold(line: str) -> str:
        return re.sub(r"\*\*(?P<txt>[^*]+)\*\*", r"<strong>\g<txt></strong>", line)

    lines = text.splitlines()
    html_lines: List[str] = [
        "<html>",
        "<body style=\"font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; line-height:1.5; color:#111;\">",
    ]

    in_list = False
    for raw in lines:
        line = raw.strip()
        if not line:
            if in_list:
                html_lines.append("</ol>")
                in_list = False
            continue

        line = replace_bold(replace_links(line))

        if line.lower().startswith("federal ") or line.startswith("Federal (SAM.gov)"):
            if in_list:
                html_lines.append("</ol>")
                in_list = False
            html_lines.append("<h2><strong>Federal (SAM.gov)</strong></h2>")
            continue
        if line.strip() == "State" or line.lower().startswith("state"):
            if in_list:
                html_lines.append("</ol>")
                in_list = False
            html_lines.append("<h2><strong>State</strong></h2>")
            continue

        if re.match(r"^\d+\.\s+", line):
            if not in_list:
                html_lines.append("<ol>")
                in_list = True
            # Emphasize Title and Agency if present (split on —)
            parts = [p.strip() for p in line.split("—")]
            if len(parts) >= 5:
                title = parts[0].split(".", 1)[1].strip() if "." in parts[0] else parts[0]
                agency = parts[1]
                rest = " — ".join(parts[2:])
                li = f"<li><strong>{title}</strong> — <strong>{agency}</strong> — {rest}</li>"
                html_lines.append(li)
            else:
                html_lines.append(f"<li>{line}</li>")
            continue

        # fallback paragraph
        html_lines.append(f"<p>{line}</p>")

    if in_list:
        html_lines.append("</ol>")

    html_lines.append("</body>")
    html_lines.append("</html>")
    return "\n".join(html_lines)


def send_email(smtp_host: str, smtp_port: int, smtp_user: str, smtp_pass: str, use_tls: bool, sender: str, recipient: str, subject: str, body: str, html_body: Optional[str] = None) -> None:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    if use_tls:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)


def run_prompt(model: str, temperature: float, prompt_text: str, system_instructions: Optional[str]) -> str:
    client = create_client()

    # Prefer the Responses API. Fallback to Chat Completions if needed.
    try:
        response = client.responses.create(
            model=model,
            input=prompt_text if not system_instructions else [
                {
                    "role": "system",
                    "content": system_instructions,
                },
                {
                    "role": "user",
                    "content": prompt_text,
                },
            ],
            temperature=temperature,
        )

        # New SDKs expose a convenience property for text output
        text = getattr(response, "output_text", None)
        if isinstance(text, str) and text.strip():
            return text.strip()

        # If the SDK version doesn't have output_text, fall back to assembling text
        if hasattr(response, "output") and isinstance(response.output, list):
            parts = []
            for item in response.output:
                if getattr(item, "type", None) == "message":
                    for content_part in getattr(item, "content", []) or []:
                        if getattr(content_part, "type", None) == "output_text":
                            parts.append(getattr(content_part, "text", ""))
            joined = "\n".join(p for p in parts if p)
            if joined.strip():
                return joined.strip()

        # Last resort: return stringified response
        return str(response)
    except Exception:
        # Fallback to Chat Completions for older orgs
        chat = client.chat.completions.create(
            model=model,
            temperature=temperature,
            messages=[
                *( [ {"role": "system", "content": system_instructions } ] if system_instructions else [] ),
                {"role": "user", "content": prompt_text},
            ],
        )
        return chat.choices[0].message.content.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a contract search prompt using the OpenAI API.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Model ID to use (default: %(default)s)")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature (default: %(default)s)")
    parser.add_argument(
        "--system",
        default=(
            "You are a precise research assistant. If web browsing is available, use it to verify links and dates. "
            "Return individual listing/detail pages, not generic portal searches. If you cannot verify a direct listing, "
            "omit it rather than outputting a portal search link."
        ),
        help="Optional system instructions to precede the user prompt.",
    )
    parser.add_argument(
        "--states",
        default="CA,TX,NY,VA,FL",
        help="Comma-separated state codes or 'ALL' to search all states (default: CA,TX,NY,VA,FL)",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=30,
        help="Prefer notices posted within this many days (default: 30)",
    )
    parser.add_argument(
        "--min-federal",
        type=int,
        default=5,
        help="Minimum number of federal listings to return (default: 5)",
    )
    parser.add_argument(
        "--min-state",
        type=int,
        default=5,
        help="Minimum number of state listings to return (default: 5)",
    )
    parser.add_argument(
        "--email-to",
        default=None,
        help="Email address to send results to (enables SMTP send)",
    )
    parser.add_argument(
        "--email-from",
        default=None,
        help="From email address (required if --email-to is set)",
    )
    parser.add_argument(
        "--email-subject",
        default="Cisco/Dell Government IT Opportunities",
        help="Email subject (default provided)",
    )
    parser.add_argument(
        "--email-format",
        choices=["text", "html"],
        default="text",
        help="Email body format when sending (default: text)",
    )
    args = parser.parse_args()

    normalized = args.states.strip()
    all_states = normalized.upper() in {"ALL", "ALL_STATES", "ALL-STATES", "US", "USA", "UNITED STATES"}
    selected_states = [] if all_states else [s.strip() for s in normalized.split(",") if s.strip()]

    prompt_text = build_prompt(
        selected_states=selected_states,
        lookback_days=args.lookback_days,
        min_federal=args.min_federal,
        min_state=args.min_state,
        all_states=all_states,
    )

    output_text = run_prompt(
        model=args.model,
        temperature=args.temperature,
        prompt_text=prompt_text,
        system_instructions=args.system,
    )
    print(output_text)

    if args.email_to:
        sender = args.email_from or os.getenv("SMTP_USER")
        if not sender:
            print("Email not sent: --email-from or SMTP_USER is required when using --email-to.")
            sys.exit(2)

        smtp_host = os.getenv("SMTP_HOST")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER", "")
        smtp_pass = os.getenv("SMTP_PASS", "")
        use_tls = os.getenv("SMTP_USE_TLS", "1") == "1"

        if not smtp_host or not smtp_user or not smtp_pass:
            print("Email not sent: SMTP_HOST, SMTP_USER, and SMTP_PASS environment variables are required.")
            sys.exit(2)

        html_body = markdownish_to_html(output_text) if args.email_format == "html" else None

        try:
            send_email(
                smtp_host=smtp_host,
                smtp_port=smtp_port,
                smtp_user=smtp_user,
                smtp_pass=smtp_pass,
                use_tls=use_tls,
                sender=sender,
                recipient=args.email_to,
                subject=args.email_subject,
                body=output_text,
                html_body=html_body,
            )
            print(f"Email sent to {args.email_to}.")
        except Exception as e:
            print(f"Failed to send email: {e}")
            sys.exit(2)


if __name__ == "__main__":
    main()


