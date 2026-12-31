"""
================================================================================
Line Converter
================================================================================
SAD2XS: The unofficial Strategic Accelerator Design (SAD) to Xsuite converter

This file is part of the SAD2XS project, licensed under the Apache License Version 2.0.
See LICENSE for details.

Authors:    John P. T. Salvesen
Email:      john.salvesen@cern.ch
Date:       2026-12-31
================================================================================
"""

################################################################################
# Required Packages
################################################################################
import logging

import xtrack as xt

from ..config import COMPOUND_LINE_SUFFIX, REVERSED_LINE_SUFFIX

from ._000_helpers import (
    create_sad_fringe_taylor_map,
    negate_sad_value)

logger  = logging.getLogger(__name__)

################################################################################
# Component Reversal
################################################################################
def create_reversed_component(
        component:              str,
        environment:            xt.Environment,
        offset_marker_names:    frozenset[str]  = frozenset()) -> str:
    """
    Create (or identify) the reversed counterpart of one line component.

    A reversed component name always starts with `-`. For element
    types whose physics genuinely differs under reversal (Bend:
    entry/exit edge angles AND fringe fields (fint/hgap) swapped;
    UniformSolenoid: ks negated; SAD fringe Taylor maps: rebuilt for the
    opposite face; MULT hard quadrupolar edges: cloned with entry/exit
    toggled; Translation/TimeDelay/Rotation: cloned so the reversed line
    gets its own copy; Marker elements that are SAD OFFSET markers:
    identified rather than cloned, so later offset-marker handling can
    still find them by name), a genuinely reversed clone is created.
    A Quadrupole used as a simplified SAD MULT is also cloned when it has
    one-sided native edge activity. Every other element type (Drift, ordinary
    Quadrupole, Sextupole, Octupole, Multipole, Cavity, plain Marker,
    Aperture) is direction-symmetric, so the `-` prefix is simply dropped and
    the original element reused.

    Parameters
    ----------
    component : str
        The reversed component name, e.g. "-QF1" (must start with `-`).
    environment : xt.Environment
        The Xsuite environment containing `component[1:]`.
    offset_marker_names : frozenset of str, optional
        Lowercase names of MARK/MONI/BEAMBEAM elements that carry a SAD
        OFFSET, used to distinguish an offset marker (identified, not
        cloned) from an ordinary marker (reused as-is). Defaults to an
        empty frozenset.

    Returns
    -------
    str
        The name to use for this component in the reversed line:
        either the original `component` (if a genuine reversed clone
        was created or identified) or `component[1:]` (if the element
        is direction-symmetric).
    """

    assert component.startswith("-"), """Component must start with "-" to be reversed"""
    fringe_taylor_maps = environment.metadata.get(
        "sad2xs", {}).get("fringe_taylor_maps", {})
    hard_quadrupolar_edges = environment.metadata.get(
        "sad2xs", {}).get("mult_hard_quadrupolar_edges", {})
    native_fringe_faces = environment.metadata.get(
        "sad2xs", {}).get("mult_native_fringe_faces", {})
    source_name  = component[1:]
    native_faces = native_fringe_faces.get(source_name)

    # Cannot overwrite elements, so must remove and recreate
    if component in environment.element_dict:
        environment.element_dict.pop(component)

    ########################################
    # Bend
    ########################################
    if isinstance(environment.element_dict[component[1:]], xt.Bend):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        environment[component].edge_entry_angle  =\
            environment[component[1:]].edge_exit_angle
        environment[component].edge_exit_angle   =\
            environment[component[1:]].edge_entry_angle
        environment[component].edge_entry_fint   =\
            environment[component[1:]].edge_exit_fint
        environment[component].edge_exit_fint    =\
            environment[component[1:]].edge_entry_fint
        environment[component].edge_entry_hgap   =\
            environment[component[1:]].edge_exit_hgap
        environment[component].edge_exit_hgap    =\
            environment[component[1:]].edge_entry_hgap
        environment[component].edge_entry_active =\
            environment[component[1:]].edge_exit_active
        environment[component].edge_exit_active  =\
            environment[component[1:]].edge_entry_active
        if component[1:] in native_fringe_faces:
            native_fringe_faces[component] = {
                "edge_entry_active": bool(
                    environment[component].edge_entry_active),
                "edge_exit_active": bool(
                    environment[component].edge_exit_active)}

    ########################################
    # SAD MULT represented by a Quadrupole
    ########################################
    elif native_faces is not None \
            and native_faces["edge_entry_active"] \
            != native_faces["edge_exit_active"] \
            and isinstance(environment.element_dict[source_name], xt.Quadrupole):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        environment[component].edge_entry_active =\
            environment[component[1:]].edge_exit_active
        environment[component].edge_exit_active  =\
            environment[component[1:]].edge_entry_active
        native_fringe_faces[component] = {
            "edge_entry_active": bool(
                environment[component].edge_entry_active),
            "edge_exit_active": bool(
                environment[component].edge_exit_active)}

    ########################################
    # Solenoid
    ########################################
    elif isinstance(environment.element_dict[component[1:]], xt.UniformSolenoid):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        environment[component].ks  *= -1

    ########################################
    # Transverse Reference Shift
    ########################################
    elif isinstance(environment.element_dict[component[1:]], xt.Translation):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        # Here we need the - sign on the element to ID with solenoids

    ########################################
    # Longitudinal Reference Shift
    ########################################
    elif isinstance(environment.element_dict[component[1:]], xt.TimeDelay):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        # Here we need the - sign on the element to ID with solenoids

    ########################################
    # Rotation
    ########################################
    elif isinstance(environment.element_dict[component[1:]], xt.Rotation):
        environment.new(
            name      = component,
            prototype = component[1:],
            mode      = "clone")
        # Here we need the - sign on the element to ID with solenoids

    ########################################
    # SAD Fringe Taylor Map
    ########################################
    elif component[1:] in fringe_taylor_maps:
        parameters = fringe_taylor_maps[component[1:]]
        parent_rotation = parameters.get(
            "parent_rotation", negate_sad_value(parameters["field_rotation"]))
        soft_quadrupole = None
        if parameters["a"] != 0.0 or parameters["b"] != 0.0:
            soft_quadrupole = {
                "a": negate_sad_value(parameters["a"]),
                "b": parameters["b"]}
            if "relative_rotation" in parameters:
                soft_quadrupole["relative_rotation"] = parameters[
                    "relative_rotation"]
        create_sad_fringe_taylor_map(
            environment,
            name                = component,
            soft_quadrupole     = soft_quadrupole,
            hard_dipole         = parameters.get("hard_dipole"),
            alignment           = {
                "shift_x":   parameters["shift_x"],
                "shift_y":   parameters["shift_y"],
                "rot_s_rad": parent_rotation},
            is_exit            = not parameters.get("is_exit", False))

    ########################################
    # SAD MULT Hard Quadrupolar Edge
    ########################################
    elif component[1:] in hard_quadrupolar_edges:
        source = environment.element_dict[component[1:]]
        environment.element_dict[component] = source.copy()
        environment[component].is_exit = not source.is_exit
        hard_quadrupolar_edges[component] = {}

    ########################################
    # Offset Marker (Mark, Moni, BeamBeam all convert to xt.Marker)
    ########################################
    elif isinstance(environment.element_dict[component[1:]], xt.Marker) \
            and component[1:].lower() in offset_marker_names:
        # Here we need the - sign on the element to ID offset markers
        environment.element_dict[component] = environment.element_dict[component[1:]]

    ########################################
    # Drift, Quadrupole, Sextupole, Octupole, Multipole, Cavity, Marker, Aperture
    ########################################
    else:
        component = component[1:]

    return component

################################################################################
# Convert Lines
################################################################################
def convert_lines(
        parsed_lattice_data:    dict,
        environment:            xt.Environment) -> None:
    """
    Build every parsed SAD LINE as an Xsuite line, handling reversals.

    Build referenced sublines first, using declaration order when several
    lines are ready.

    A component referencing a soft-edge-fringe compound is first
    redirected there from the bare `{name}` SAD element name. Reversed
    line references (`-LINENAME`)
    are then resolved in three passes: (1) reversed real (imported)
    sublines have their element order reversed and every component
    negated; (2) reversed generated sublines (e.g. solenoid/reference-
    shift/thick-cavity sub-lines, which are never reordered) have
    every component negated but keep their order; (3) any remaining
    reversed component (a single element, not a subline) is resolved
    directly via `create_reversed_component`. Reversed sublines, real
    and generated alike, are deduplicated by name, so repeated
    references reuse the same reversed line.

    Parameters
    ----------
    parsed_lattice_data : dict
        Parsed lattice data, as returned by `parse_sad_file`.
    environment : xt.Environment
        The Xsuite environment to build lines into. Must already have
        every element and any generated sub-lines (solenoids,
        reference shifts, etc.) created.

    Raises
    ------
    ValueError
        If the SAD line references contain a cycle, or if a reversed
        subline reference survives both reversal passes.
    """
    ########################################
    # Get the required data
    ########################################
    parsed_lines = parsed_lattice_data["lines"]

    remaining_lines = {}
    for parent_line_name, components in parsed_lines.items():
        component_names                   = (component.removeprefix("-") for component in components)
        remaining_lines[parent_line_name] = [
            component_name for component_name in component_names if component_name in parsed_lines]

    # A line is ready once all its sublines are already in the conversion order.
    line_order = []
    while remaining_lines:
        for candidate_line_name, subline_names in remaining_lines.items():
            if not any(subline_name in remaining_lines for subline_name in subline_names):
                break
        else:
            # Every remaining line references another remaining line.
            reference_chain      = []
            unresolved_line_name = next(iter(remaining_lines))
            while unresolved_line_name not in reference_chain:
                reference_chain.append(unresolved_line_name)
                unresolved_line_name = next(
                    subline_name for subline_name in remaining_lines[unresolved_line_name]
                    if subline_name in remaining_lines)
            cycle_start = reference_chain.index(unresolved_line_name)
            cycle       = " -> ".join(reference_chain[cycle_start:] + [unresolved_line_name])
            raise ValueError(f"Cyclic SAD LINE references: {cycle}")

        line_order.append(candidate_line_name)
        del remaining_lines[candidate_line_name]

    offset_marker_names = {
        name.lower()
        for marker_type in ("mark", "moni", "beambeam")
        for name, marker in parsed_lattice_data["elements"].get(marker_type, {}).items()
        if "offset" in marker}

    ########################################
    # Convert lines
    ########################################
    for line in line_order:
        # Work on a copy: the passes below rewrite entries in place, and
        # that must never leak back into parsed_lattice_data["lines"]
        # -- other converter stages (offset markers) rely on it staying
        # an unmutated record of what SAD actually declared.
        components = list(parsed_lines[line])

        ########################################################################
        # Handle soft-edge-fringe compound references
        ########################################################################
        # Element converters give a fringe/body compound's wrapping line a
        # suffixed name so the body can keep the bare SAD name. Redirect any
        # component referencing "{name}" onto it.
        for i, component in enumerate(components):
            is_reversed     = component.startswith("-")
            base_name       = component[1:] if is_reversed else component
            compound_name   = f"{base_name}{COMPOUND_LINE_SUFFIX}"
            if compound_name in environment.lines:
                components[i] = f"-{compound_name}" if is_reversed else compound_name

        ########################################################################
        # Handle reversed real sublines
        ########################################################################
        for i, component in enumerate(components):

            # If the component is negative, and is one of the imported lines, it is a real subline
            if "-" in component \
                    and component[1:] in parsed_lines:

                reversed_line_name      = component[1:] + REVERSED_LINE_SUFFIX

                # Check if the line hasn't already been reversed (duplicate element)
                if reversed_line_name in environment.lines:
                    components[i] = reversed_line_name
                    continue

                reversed_line_elements  = environment.lines[component[1:]].element_names

                # If it is a real subline, reverse the order of the elements
                reversed_line_elements  = list(reversed(reversed_line_elements))

                # Negate the individual elements
                reverse_handled_components  = []
                for component in reversed_line_elements:
                    if component.startswith("-"):
                        component = component[1:]
                    else:
                        component = create_reversed_component(
                            f"-{component}", environment, offset_marker_names)
                    reverse_handled_components.append(component)

                environment.new_line(
                    name        = reversed_line_name,
                    components  = reverse_handled_components)

                components[i] = reversed_line_name

        ########################################################################
        # Handle reversed generated sublines
        ########################################################################
        for i, component in enumerate(components):

            # Line and not from the importer: generated line
            # This is done to handle solenoids, ref shifts, thick cavities etc
            if "-" in component \
                    and component[1:] not in parsed_lines \
                    and component[1:] in environment.lines:
                # Checks for:
                #   - negative sign
                #   - The line is generated, not imported (parsed lines)
                #   - The line exists in the environment (to be reversed)

                reversed_line_name      = component[1:] + REVERSED_LINE_SUFFIX

                # Check if the line hasn't already been reversed (duplicate element)
                if reversed_line_name in environment.lines:
                    components[i] = reversed_line_name
                    continue

                reversed_line_elements = list(
                    environment.lines[component[1:]].element_names)

                fringe_names = environment.metadata.get(
                    "sad2xs", {}).get("fringe_taylor_maps", {})
                if any(name in fringe_names for name in reversed_line_elements):
                    # Unlike coordinate wrappers, the compound represents
                    # distinct entrance/body/exit maps. SAD's -NAME operator
                    # traverses those maps in the opposite order.
                    reversed_line_elements.reverse()

                reverse_handled_components  = []
                for component in reversed_line_elements:
                    if component.startswith("-"):
                        component = component[1:]
                    else:
                        component = create_reversed_component(
                            f"-{component}", environment, offset_marker_names)
                    reverse_handled_components.append(component)

                environment.new_line(
                    name        = reversed_line_name,
                    components  = reverse_handled_components)

                components[i] = reversed_line_name

        ########################################################################
        # Handle other reversed components
        ########################################################################
        reverse_handled_components  = []
        for component in components:

            if "-" in component:
                # Reversed sublines were replaced by their reversed lines in
                # the passes above; a remaining line reference here means that
                # replacement logic missed a case.
                if component[1:] in environment.lines:
                    raise ValueError(
                        f"""Reversed subline "{component}" in line "{line}" """
                        "survived the subline reversal passes. This is a "
                        "SAD2XS internal error: please report it with the "
                        "lattice file.")
                reverse_handled_components.append(
                    create_reversed_component(component, environment, offset_marker_names))
            else:
                reverse_handled_components.append(component)

        environment.new_line(
            name        = line,
            components  = reverse_handled_components)

    logger.info(f"Converted {len(parsed_lines)} lines")
