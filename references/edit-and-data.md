# Existing artwork and measurement panels

**Inspect the source before choosing a drawing route.** For a layered vector, keep the original file path and SHA-256 and make a working copy. Inspect the actual element tree, labels, transforms, parent groups, inherited styles, marker definitions and clip paths. If the requested element lacks an ID, locate it by a unique structural selector in its original layer and record that selector when assigning an ID. For grouped panels identify shared defs; clone a shared style/marker before changing only one instance. For .drawio or PPTX edit the native objects in a copy and include that native format. Render the actual native source before and after. If only a flat original is supplied, preserve it and identify any vector reconstruction or editable overlay explicitly.

**Perform the requested delta.** For an SVG element with a unique ID, prepare a UTF-8 JSON array of changes. Example work order: change only a leaf text label from “Review” to “Peer review”. An illustrative operation is

    [{"id":"label-2","field":"text","before":"Review","after":"Peer review","source":"example work order, sentence 1"}]

Use `python "$S/scripts/figure.py" edit original.svg changes.json revised.svg`. Exact old values make stale edits fail before writing. To change an edge's sign update its actual terminal, its semantic record and any affected legend. Use explicit XML subtree edits for structural changes (record IDs added/removed, old/new endpoint and evidence); preserve unrelated objects and hierarchy. Regenerate affected model-driven layers from the updated model where that model is the authoritative source. Never use a full redraw as evidence of a local edit.

**Check locality.** Render both revisions with identical backend, canvas, fonts and DPI. Choose the expected change rectangles on the *before* preview, including intended new label extent, and save their pixel coordinates as half-open [left,top,right,bottom] arrays. Run

    python "$S/scripts/edit_diff.py" original.png revised.png regions.json delta.json

Inspect changed_inside, changed_outside and outside_bbox; a visible requested change should affect pixels inside its region. Confirm the changed text, geometry and endpoints separately. If the request calls for a canvas resize or global style change, compare unaffected object attributes and IDs instead. Retain revision, source hashes, actual operations, review status and pre/post previews under distinguishable names.

**Quantitative panels.** Use the supplied table, inspect units and definitions, and retain original rows. For XLSX read the intended sheet and range including headers, record missing/censored values and preserve record IDs in any derivative CSV. For measured XY points, use scripts/series.py with a JSON spec:

    {"table":"records.csv","x":"time_s","y":"response","group":"group","xlabel":"Time (s)","ylabel":"Response (a.u.)","styles":{"A":{"color":"#0072b2","marker":"o"}},"size_mm":[90,60]}

    python "$S/scripts/series.py" spec.json /app/output/measurements.svg

The table path is relative to the spec. The tool validates category coverage and finite values, writes one SVG group per row and emits a mapping of data records, values, units via the axis spec, style and source hash. For a scatterplot leave connection disabled. Use connect_in_record_order only for an ordered series justified by the source. For other chart forms implement the actual requested encodings and save runnable plotting code, original input references and configuration. Carry through source-defined error bars and scale; read actual counts and ranges back from the data. For continuous mappings record units, limits, direction, clipping and missing-value style, then generate legend ticks with the identical transform. Mixed timepoints, species and incomparable units require separate series/axes. A figure caption containing a trend cannot supply missing raw measurements.
