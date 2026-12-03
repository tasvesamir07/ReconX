# Security Policy

## Scope & Authorized Use

ReconX is an authorized security assessment platform. All scanning, probing, and reconnaissance capabilities are strictly gated by signed domain authorization records, moderator review, deterministic SSRF blocklists (RFC 1918, loopback, link-local, and cloud metadata endpoints), and per-preset non-destructive check plans.

## Supported Versions

| Version | Supported |
| --- | --- |
| `main` (v1.x) | Yes |

## Reporting a Vulnerability

If you discover a security vulnerability in ReconX itself:

1. **Do not** open a public GitHub issue with exploit details.
2. Email the security maintainers or open a private GitHub Security Advisory.
3. Include steps to reproduce, affected files/endpoints, and potential impact.
4. We will acknowledge receipt within 48 hours and provide a remediation timeline.
