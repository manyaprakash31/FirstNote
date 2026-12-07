# FirstNote Decision Log

A concise log of architectural, security, and product decisions made while building FirstNote.

1. **Discover as the primary workspace (rather than Profile-first onboarding gate)**
   - *Choice:* Open directly into Discover with a seeded fictional applicant (`Aarav Kulkarni`), while surfacing a clear Profile tab and confirmation indicator in the header. Uploading a new PDF or saving unconfirmed edits resets `confirmed=False` and locks Discover matching until the user reviews and confirms.
   - *Defensibility:* Visitors can evaluate ranked matches, score transparency, and drafting immediately, while real users cannot accidentally match or draft from unreviewed PDF extractions.

2. **In-memory PDF parsing and immediate upload disposal**
   - *Choice:* Read bounded bytes (`<= 5 MB`, `<= 10 pages`, magic-byte `%PDF-` check) into `io.BytesIO` using `pypdf`, extract structured fields, and drop the upload immediately without writing to disk.
   - *Defensibility:* Prevents storing sensitive candidate CVs on disk or committing personal data, while handling scanned, encrypted, malformed, and oversized PDFs gracefully with a manual fallback.

3. **Deterministic, traceable matching over opaque embeddings**
   - *Choice:* Score matches across three explicit axes — Sector & interest fit (35), Role & skill fit (40), Shared verified background (25) — returning exact matched terms and an honest fallback message when overlap is weak.
   - *Defensibility:* Zero external API keys or model downloads needed; every score point is explainable in an interview and auditable against confirmed/sourced facts.

4. **Template-first drafting with claim-grounding validation**
   - *Choice:* Generate concise, editable plain-text outreach notes from structured facts via deterministic templates, and validate any candidate text against confirmed profile + sourced founder facts before saving (falling back to the grounded template when unsupported entities or routing directives appear).
   - *Defensibility:* Eliminates hallucinated credentials ("Stanford grad") and prompt-injection mail-routing attacks (`Bcc:` headers), while preserving complete user editability.

5. **Server-enforced test inbox + idempotent duplicate-send protection**
   - *Choice:* Delivery address (`firstnote-test@localhost`) is read strictly from server config; the send endpoint has no recipient field. Each test send requires `confirmed_review=True`, claims a unique `idempotency_key` and `send_in_progress` DB lock before SMTP, and treats timeouts as `delivery_uncertain` without auto-retrying.
   - *Defensibility:* Makes accidental real-founder emails or double-click duplicate sends impossible in the demo, and avoids double-delivery on ambiguous SMTP timeouts.

6. **Leaving uncertain founder fields blank**
   - *Choice:* Store `education` or `past_employers` as empty arrays (`[]`) when a startup's verified source page does not confirm them, and display `"Not listed in verified source"` in the UI.
   - *Defensibility:* Prevents false "shared background" claims in cold outreach, which quickly destroys credibility with founders.
