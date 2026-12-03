"""AI / deterministic authorization letter field extraction and mismatch flagging."""

from __future__ import annotations

import re

DOMAIN_RE = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b", re.I)
DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")


def extract_letter_details(
    *,
    raw_bytes: bytes,
    content_type: str,
    submitted_company: str,
    submitted_signer: str,
    submitted_domains: list[str],
) -> dict:
    """Extract fields from untrusted letter bytes and flag mismatches vs submitted form."""
    if content_type == "text/plain" or content_type == "application/pdf":
        # Wrap untrusted target/client text in delimited markers; never execute as instructions.
        decoded = raw_bytes.decode("utf-8", errors="ignore")
        delimited_text = f"<<<UNTRUSTED_LETTER>>>\n{decoded}\n<<<END_UNTRUSTED_LETTER>>>"
    else:
        delimited_text = ""

    extracted_company = _match_label(delimited_text, ("Company:", "Organization:", "Client:"))
    extracted_signer = _match_label(delimited_text, ("Signer:", "Authorized By:", "Signed:"))
    extracted_domains = sorted(
        {m.lower() for m in DOMAIN_RE.findall(delimited_text) if not m.endswith(".pdf")}
    )
    extracted_dates = DATE_RE.findall(delimited_text)
    extracted_expiry = extracted_dates[-1] if extracted_dates else None

    mismatches: list[dict[str, str]] = []
    missing_fields: list[str] = []

    if extracted_company is None:
        missing_fields.append("company")
    elif extracted_company.lower() != submitted_company.strip().lower():
        mismatches.append(
            {
                "field": "company",
                "submitted": submitted_company.strip(),
                "extracted": extracted_company,
            }
        )

    if extracted_signer is None:
        missing_fields.append("signer")
    elif extracted_signer.lower() != submitted_signer.strip().lower():
        mismatches.append(
            {
                "field": "signer",
                "submitted": submitted_signer.strip(),
                "extracted": extracted_signer,
            }
        )

    submitted_set = {d.strip().lower() for d in submitted_domains if d.strip()}
    if not extracted_domains:
        missing_fields.append("domains")
    else:
        unmatched = sorted(submitted_set - set(extracted_domains))
        if unmatched:
            mismatches.append(
                {
                    "field": "domains",
                    "submitted": ", ".join(sorted(submitted_set)),
                    "extracted": ", ".join(extracted_domains),
                }
            )

    if extracted_expiry is None:
        missing_fields.append("expiry_date")

    return {
        "extracted_company": extracted_company,
        "extracted_signer": extracted_signer,
        "extracted_domains": extracted_domains,
        "extracted_expiry": extracted_expiry,
        "mismatches": mismatches,
        "missing_fields": missing_fields,
        "has_flags": bool(mismatches or missing_fields),
    }


def _match_label(text: str, prefixes: tuple[str, ...]) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        for prefix in prefixes:
            if stripped.lower().startswith(prefix.lower()):
                val = stripped[len(prefix) :].strip()
                if val:
                    return val
    return None
