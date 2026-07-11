# Security Policy

## Supported versions

Security fixes are applied to the latest release line. The project is currently pre-1.0.

## Reporting a vulnerability

Do not open a public issue for an unpatched vulnerability. Use GitHub's private vulnerability reporting feature when enabled, or contact the repository owner through the private contact method listed on their GitHub profile.

Include the affected version, reproduction steps, impact, and any suggested mitigation. Do not include private documents or credentials.

## Deployment boundary

This application has no authentication and is designed for localhost use. The default Compose configuration binds to `127.0.0.1`. Exposing it to a network or the public internet is unsupported without an authentication and authorization layer, TLS, upload limits, and additional hardening.
