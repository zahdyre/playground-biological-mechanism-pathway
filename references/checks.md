# Verify the case

Run the checker from the installed Skill with the original case JSON, output directory, actual figure paths, and evidence model. Paths passed to --artifact are relative to the output directory.

    python scripts/check_case.py /input/case.json /app/output --model /app/output/model.json --artifact pathway.svg --artifact pathway.pdf --artifact pathway.png --report /app/work/check.json

Repeat --artifact for all required deliverables and --model for multiple evidence models. For revised source artwork or plots use --ledger with a JSON object containing sources and elements. Each source has id, file, locator, optional quote and sha256; each element has id and an evidence array. Set --source-root when the source paths are relative to a directory other than the case file's parent.

The report lists source hashes, output hashes, structural checks and review items. Verify PDF quotations against the actual page, visual encodings against measurements, and editing scope against the change request. Exit code 0 indicates that the implemented checks passed, 1 indicates a failed check, and 2 means contract interpretation still requires review. JSON Schema validation requires jsonschema; other checks use Pillow and Poppler as described in SKILL.md.
