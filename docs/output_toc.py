"""Expose Markdown headings in nbsphinx output cells to Sphinx's TOC.

Sphinx's TOC collector only treats section nodes that are direct children of
another section (or the document) as headings. nbsphinx's rendered Markdown
output sections are nested inside output containers, so the collector skips
them. This extension adds temporary, TOC-only section nodes at the appropriate
document-section level, while leaving the rendered notebook output in place.

The temporary sections are removed after TOC collection. They reuse the
original heading IDs while present, but the original sections keep those IDs
throughout the build. This lets Sphinx's figure-numbering traversal safely
visit every section; the temporary duplicates are gone before writing output."""

from __future__ import annotations

from docutils import nodes
from sphinx.application import Sphinx

_OUTPUT_CONTAINER_CLASSES = {"nboutput", "output_area"}
_TOC_MARKER = "_conflowgen_output_toc_entry"


def _output_container_ancestor(node: nodes.Node) -> nodes.Element | None:
    parent = node.parent
    while isinstance(parent, nodes.Element):
        if set(parent.get("classes", [])) & _OUTPUT_CONTAINER_CLASSES:
            return parent
        parent = parent.parent
    return None


def _clone_section_for_toc(section: nodes.section) -> nodes.section | None:
    """Copy only a section's title and nested section structure."""
    if not section.children or not isinstance(section[0], nodes.title):
        return None

    section_ids = list(section.get("ids", []))
    clone = nodes.section(ids=section_ids)
    clone[_TOC_MARKER] = True
    clone += section[0].deepcopy()

    # Keep the original section IDs intact. Sphinx's figure-numbering pass
    # traverses every section in the doctree and expects each one to have an
    # ID. The temporary clone is removed on doctree-resolved, before the final
    # document is written, so only the original heading owns the anchor in
    # the rendered HTML.

    def copy_nested_sections(source: nodes.Element, destination: nodes.section) -> None:
        for child in source.children:
            if isinstance(child, nodes.section):
                nested = _clone_section_for_toc(child)
                if nested is not None:
                    destination += nested
            elif isinstance(child, nodes.Element):
                copy_nested_sections(child, destination)

    copy_nested_sections(section, clone)
    return clone


def add_output_headings_to_toc(app: Sphinx, doctree: nodes.document) -> None:
    """Add temporary TOC entries for Markdown headings in output cells."""
    del app
    for section in list(doctree.findall(nodes.section)):
        output_container = _output_container_ancestor(section)
        if output_container is None:
            continue

        # Process only the outermost section in an output container. Its
        # cloned subtree will include any nested output headings.
        parent = section.parent
        nested_in_output_section = False
        while isinstance(parent, nodes.Element) and parent is not output_container:
            if isinstance(parent, nodes.section):
                nested_in_output_section = True
                break
            parent = parent.parent
        if nested_in_output_section:
            continue

        clone = _clone_section_for_toc(section)
        if clone is None:
            continue

        # Place the synthetic entry alongside the nearest enclosing
        # document section, not inside the nbsphinx output wrapper.
        destination: nodes.Element = doctree
        parent = section.parent
        while isinstance(parent, nodes.Element):
            if isinstance(parent, nodes.section) and _output_container_ancestor(parent) is None:
                destination = parent
                break
            parent = parent.parent
        destination += clone


def remove_temporary_toc_sections(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    """Remove synthetic sections after Sphinx has collected the document TOC."""
    del app, docname
    for section in list(doctree.findall(nodes.section)):
        if section.get(_TOC_MARKER):
            section.parent.remove(section)


def setup(app: Sphinx) -> dict[str, object]:
    app.connect("doctree-read", add_output_headings_to_toc, priority=500)
    app.connect("doctree-resolved", remove_temporary_toc_sections)
    return {"version": "0.1", "parallel_read_safe": True}
