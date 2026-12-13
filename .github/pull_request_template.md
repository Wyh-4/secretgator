## What changed

<!-- One or two sentences. Link the issue if there is one: Closes #123 -->

## Type

- [ ] Fix
- [ ] New entity type / detection rule
- [ ] OCR / image pipeline
- [ ] UI / UX
- [ ] Docs / packaging

## Checklist

- [ ] `pytest backend/tests -q` passes
- [ ] `npm --prefix frontend run build` passes (if UI changed)
- [ ] No real secrets, tokens, personal data or customer data in code, samples or screenshots
- [ ] If detection rules changed: added a regression sample or test case
- [ ] Redaction still works offline (no network added to `/api/redact` or `/api/ocr`)
- [ ] `/api/analyze` still refuses non-redacted text

## Notes for reviewers

<!-- Anything tricky, screenshots, before/after -->
