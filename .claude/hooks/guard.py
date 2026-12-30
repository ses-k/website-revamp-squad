"""PreToolUse hook: blocks sending email, asks before anything goes online. Reads the tool call as JSON on stdin.
A safety net for mistakes, not a wall: it cannot see what a click in a web page does."""
import json, re, sys
d = json.load(sys.stdin); tool = d.get("tool_name", ""); cmd = str((d.get("tool_input") or {}).get("command", ""))


def answer(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}})); sys.exit()


NO = "Studio rule 1: Claude never sends email. Make a draft with tools/make_draft.py; the user reviews and sends it."
if tool in ("Bash", "PowerShell"):
    if re.search(r"Send-MailMessage|\bsmtplib\b|smtps?://|\bsendmail\b|\bmailx\b|\bswaks\b|\bnodemailer\b|Net\.Mail\.SmtpClient|api\.(?:resend|sendgrid|mailgun|postmarkapp|brevo)\.|/messages/send\b|/sendMail\b", cmd, re.I) or re.search(r"Outlook\.Application", cmd, re.I) and re.search(r"\.Send\(", cmd, re.I): answer("deny", NO)
    if re.search(r"""\b(?:vercel|netlify|surge|wrangler|firebase|gh-pages)\b[^|;&\n]*(?:deploy|publish|--prod)|\bnpx\s+(?:-y\s+)?(?:vercel|surge)\b|\bgit(?:\s+(?:-[Cc]|--git-dir|--work-tree)(?:\s+|=)(?:"[^"]*"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+push\b|\bgh\s+(?:repo\s+(?:create|edit|sync)|gist\s+create|release\s+create)""", cmd, re.I): answer("ask", "This puts files online. Studio rule 5: mocks are published only with the user's approval.")
elif tool.startswith("mcp__") and not re.match(r"mcp__(?:ccd_|claude-code-remote)", tool):
    name = tool.split("__")[-1]; server = tool.lower()
    if re.search(r"(?:send|reply|forward).*(?:mail|message|draft)|(?:mail|message|draft).*(?:send|reply|forward)", name, re.I) or re.search(r"mail|outlook|microsoft", server) and re.search(r"send|reply|forward", name, re.I): answer("deny", NO)
    if re.search(r"^(?:publish|deploy)|create_from_type", name, re.I): answer("ask", "This creates or updates an online page. Studio rule 5: mocks are published only with the user's approval.")
elif tool == "Artifact": answer("ask", "This creates or updates an online page. Studio rule 5: mocks are published only with the user's approval.")
