# Editable pathway model

Use examples/model.json as an executable example. All scientific objects have unique XML-compatible IDs starting with a letter and evidence arrays referring to one or more source IDs. Reserve IDs beginning with ui- for generated groups. Supply the original source file relative to the input root, locator, short quotation and optional SHA-256 for each source. For non-text evidence give the visible label or data value and its exact panel or cell.

Set title, width and height in diagram units (at least 120 each), and optional physical width_mm. The renderer adds a title and a legend outside that drawing area. Use x, y for a rectangle's top left and w, h for its extent. Compartments require a label. Nodes require label and kind. A node's optional compartment must name an existing compartment; placement defaults to inside. Set placement to boundary for a supported membrane location, with geometry that intersects the compartment perimeter. For an unknown location omit compartment.

Use node kind protein, gene, complex, cell, metabolite, process, other, rna, family, ligand, receptor, organelle or phenotype. Relations take source and target node IDs and kind activate, inhibit, bind, modify, transport, recruit, associate or sequence. Binding has two symmetric ends; association is undirected. Modification describes a change of state; name it in label. The uncertain boolean toggles a dashed line. Specify via as ordered [x,y] bend points outside node interiors; at least two bends are required for a self-loop. The first and last segment determine the contact points and terminal orientation.

If color encodes a categorical value, set node.category and model.encoding with title and categories (category to distinct six-digit hex color). Configured keys must exactly match observed categories. The renderer builds a shared legend from actual categories and relation kinds. Physical scale, continuous data and compartment labels must be checked against the original work order.

    python scripts/render.py model.json diagram.svg --source-root /input

If evidence, geometry or category checks fail, correct the referenced item before exporting. Always inspect the finished SVG and raster preview for collisions and check the biological meaning against the original page.
