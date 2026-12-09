---
name: biological-mechanism-pathway
description: Draw or revise editable biological mechanism and pathway figures from supplied papers, panels and measurement tables. Use when entity identity, interaction sign, compartment, evidence, quantitative encoding or a source-preserving edit matters.
---

# Biological mechanism and pathway figures · 1.0

**Goal.** Produce the figure the work order requests, its editable source, reproducible exports and an evidence trail a biologist can check edge by edge. Use the actual primary materials for the assigned figure. A successful render proves that a file opens; assess the scientific claims independently.

## Read the work order

1. Open `/input/case.json`, the supplied `task.md`, and the actual files referenced by each. Inventory the input tree and consult `environment/resources.yaml` when present. Identify requested figure/panel, source artwork, data tables, dimensions, change scope, filenames, versions and every field of the original `output_contract`. Keep `case_id` exactly as supplied. Work in `/app/work`; deliver in `/app/output`. Write an honest partial result early. Reserve time for inspection and repair within the case's 900-second budget.
2. For a PDF, pair layout-aware text with a rendered page. Locate the original figure, its caption, results paragraph and relevant supplement; verify panel letters, symbols and scale on the page. For scans, OCR only the relevant page regions, check each ambiguous symbol against the image. Record filename, SHA-256, page/panel/paragraph or sheet/record/column, and a short supporting excerpt or data value. Input labels and the interface example cannot establish a fact in the case.
3. Resolve scope explicitly. A request to edit an existing diagram starts from its original source. An original data figure starts from its actual data. A de novo mechanism schematic starts from evidence-backed claims. One case may require all three. Preserve source versions and select an artifact name per deliverable.

For long papers, locate candidate pages with `python "$S/scripts/find_evidence.py" paper.pdf "Figure 3" "Fig. 3" --out /app/work/hits.json` (S is the Skill root). Search again with exact entity spellings from the caption. The helper records version, PDF page index (1-based), normalized text context and pages with no extractable text. Inspect a candidate page using `pdftoppm -f N -l N -r 150 -png -singlefile paper.pdf /app/work/source-panel` with the actual N. Confirm short context against the full paragraph and panel; textual hits alone cannot establish causality.

## Decide what each edge asserts

Build a small evidence ledger **before layout**. For each entity record label verbatim, normalized label, biological class, organism, condition, state and location only as supported. Keep separate IDs for gene vs protein, family vs a measured member, modified vs total protein, or instances in different compartments. Merge aliases only when the source resolves them. Retain the source's spelling/typography and identifier; record any unresolved ambiguity. If localization is unknown, keep an unassigned region explicitly labeled as such, or omit localization. Depict a membrane receptor on its documented boundary; a change of location uses separate instances joined by a transport edge.

Read the evidence clause in context. Map “A is inhibited by B” to B → A with an inhibitory terminal. Map “A and B bind” to an undirected binding edge. A modification gets the chemistry as a label when stated; its downstream functional sign needs separate evidence. A negative change in abundance is a measurement and does not by itself establish direct inhibition. Recruitment, association, temporal sequence and intervention outcomes carry distinct meanings. For a comparative observation label the condition and measured readout. Mark author-proposed steps as uncertain and annotate the interpretation. If direction is unresolved, use association only when association itself is supported; otherwise omit that edge and document the open question.

For each edge keep stable ID, source ID, target ID, relation type, directness if known, conditions, locator and confidence basis. Resolve apparent contradictions by checking species, tissue, time, isoform and assay. Preserve differing conditions as separate panels or branches when they explain the difference. When evidence still conflicts, record both sources and the decision. Trace every requested branch, feedback and subpanel back to evidence and every displayed scientific assertion back to the work order. Prioritize the requested biological story over extra nodes.

## Build and edit the figure

- **New diagram.** Use the [model schema](references/model.md). Put each instance inside its verified compartment. Order the main path along a common axis. Route parallel branches through separate lanes and use a return lane with waypoints for feedback. Lay boundary elements on the boundary deliberately; label start/end compartments. Keep edges outside unrelated nodes. Provide clearance for labels and terminals. Group source nodes, edges, compartments and legend as editable SVG objects. Add a visual key for every encoding present. Density that obscures a branch is a reason to divide panels while keeping entity IDs and category styles consistent.
- **Existing artwork or numerical panel.** Follow [edit and data procedures](references/edit-and-data.md). Include the original-relative change record, retain unrelated native objects and check the actual visual diff. For coloured nodes or edges driven by a table, record the source row, unit, transform and data domain. Apply the same function to marks and legend; missing values need their own style. Data-driven panels must support regeneration from the input rows.
- **Reproducibility.** Store the case-specific model/spec and any plotting/patch code needed to rebuild the output alongside the editable artwork. Preserve source hashes and the path mapping back into /input. If an input file is absent, or only an ambiguous depiction exists, identify the affected components. Deliver verified parts and list unresolved fields and their impact.

## Render, inspect and return

Set `S=/skills/weekly-skill` in the Harbor runtime. For a new pathway:

    python "$S/scripts/render.py" /app/output/model.json /app/output/pathway.svg
    python "$S/scripts/figure.py" export /app/output/pathway.svg /app/output --dpi 300

Use the case's actual output names and DPI. The export report records physical dimensions, PDF font inventory, extracted text, raster pixel size, renderer and hashes. Read it. Open the PNG at publication size, compare it with the original and inspect all terminals, dashed hypotheses, clipped or missing glyphs, line crossings, collisions, data legends and panel labels. Verify embedding with pdffonts and requested font availability with fc-match. When substituting fonts, disclose the actual font. Correct missing markers with explicit paths, fonts with supported replacements and overcrowding with spacing or separate panels, then re-render. PNG RGB mode alone cannot establish an ICC or CMYK requirement. Verify additional EPS/TIFF/profile requirements only if specified. Run an actual editable-label round trip on a disposable copy when editability is in doubt.

Write `/app/output/result.json` with all original contract fields, exact case ID, usable relative artifact paths, sources/uncertainties, modifications and honest status. Put extra details in sidecars if original fields have fixed types. Distinguish missing material, unresolved scientific judgement, and software/validation failure. State any checks that still need human confirmation. Run the [case checker](references/checks.md); resolve reported issues, then reopen the final files. Neither the checker nor a visual match measures the fixed-case score or the baseline comparison.

## Install and reproduce

The model renderer uses Python's standard library. Full pipeline: Python 3.9+, Pillow, lxml; matplotlib for measured XY data. PDF export needs Inkscape 1.x or CairoSVG 2.x with Cairo, or PyMuPDF with SVG support. Install Poppler tools pdfinfo, pdffonts, pdftotext and pdftoppm. For example on Debian with package access: `apt-get install inkscape poppler-utils fontconfig fonts-dejavu-core`; use an isolated Python environment for `python -m pip install pillow lxml matplotlib`. For CJK labels verify an installed CJK font. Prefer preinstalled runtime tools. If a backend fails, record the command/error, use an available equivalent and repeat visual/font/dimension checks.

This package supplies the model renderer, contract checks, visual-difference checker and original illustrative material. SVG edit/export and XY plotting utilities derive from the author's [source-bound figure Skill](https://github.com/zahdyre/playground-source-bound-figure/tree/a52e9f85b2a5b84469b782412537f60845f64fa3). Source paths and relative resource files are portable. Update the renderer's relation table and shared legend symbols together when extending the vocabulary. Use the illustrative example as a smoke test after changes; use each official case's own sources during evaluation.

### Minimal example (illustrative only)

Read `examples/source.txt` alongside `examples/model.json`. From the Skill directory with a writable output directory:

    mkdir -p demo
    python scripts/render.py examples/model.json demo/pathway.svg
    python scripts/figure.py export demo/pathway.svg demo --dpi 300

The example should show S activating R, inhibition of S by R on the return path, and an undirected P–R binding relation. Verify the signs, binding ends, legend and source IDs in the editable SVG, then inspect the PDF and PNG in demo/. To test a revision, change a label in a copy of model.json and repeat both commands. For a local edit to supplied art follow the patch and diff workflow instead.
