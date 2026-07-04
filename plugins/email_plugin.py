"""
Email plugin — emails the generated brief once it's written.

This plugin has no section content; it hooks the post-generation
deliver(path, config) callback instead of run(config). Uses only the
standard library (smtplib), no extra dependency.

Config:
  email:
    smtp_host: smtp.gmail.com
    smtp_port: 587
    use_tls: true                  # STARTTLS — default true
    username: ${EMAIL_USERNAME}
    password: ${EMAIL_PASSWORD}    # Gmail etc. require an app password, not your account password
    from_addr: me@example.com
    to_addrs:
      - me@example.com
    subject: "Daily Brief — {date}"
    attach: false                  # false: brief text as the email body; true: as a file attachment
"""

import datetime
import os
import smtplib
import ssl
from email.message import EmailMessage


def run(config):
    return None


def deliver(path, config):
    cfg = config.get('email', {})
    if not cfg:
        return

    host      = cfg.get('smtp_host')
    from_addr = cfg.get('from_addr')
    to_addrs  = cfg.get('to_addrs')
    if not host or not from_addr or not to_addrs:
        print('  [email_plugin] smtp_host, from_addr, and to_addrs are required')
        return
    if isinstance(to_addrs, str):
        to_addrs = [to_addrs]

    with open(path) as f:
        content = f.read()

    subject = cfg.get('subject', 'Daily Brief — {date}').format(date=datetime.date.today().isoformat())

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = from_addr
    msg['To'] = ', '.join(to_addrs)

    if cfg.get('attach', False):
        msg.set_content('See attached daily brief.')
        msg.add_attachment(
            content.encode(), maintype='text', subtype='markdown', filename=os.path.basename(path),
        )
    else:
        msg.set_content(content)

    port     = int(cfg.get('smtp_port', 587))
    username = cfg.get('username')
    password = cfg.get('password')

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            if cfg.get('use_tls', True):
                server.starttls(context=ssl.create_default_context())
            if username and password:
                server.login(username, password)
            server.send_message(msg)
        print(f'  [email_plugin] sent to {msg["To"]}')
    except Exception as e:
        print(f'  [email_plugin] send failed: {e}')
