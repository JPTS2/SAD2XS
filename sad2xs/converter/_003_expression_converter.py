"""
================================================================================
Expression Converter
================================================================================
SAD2XS: The unofficial Strategic Accelerator Design (SAD) to Xsuite converter

This file is part of the SAD2XS project, licensed under the Apache License Version 2.0.
See LICENSE for details.

Authors:    John P. T. Salvesen
Email:      john.salvesen@cern.ch
Date:       2026-07-21
================================================================================
"""

################################################################################
# Required Packages
################################################################################
import logging

import xtrack as xt

from ..helpers import log_section_heading
from ._000_helpers import parse_expression
from ._001_parser import EXPRESSION_TOKEN_PATTERN

logger  = logging.getLogger(__name__)

################################################################################
# Convert Deferred Expressions
################################################################################
def convert_expressions(
        parsed_lattice_data:    dict,
        environment:            xt.Environment) -> None:
    """
    Convert SAD globals and deferred expressions into live xdeps
    expressions in the Xsuite environment.

    Register globals first. Within each group, register dependencies
    before the expressions that use them.

    Parameters
    ----------
    parsed_lattice_data : dict
        Parsed lattice data, as returned by `parse_sad_file`.
    environment : xt.Environment
        The Xsuite environment to register variables and expressions
        into.

    Raises
    ------
    ValueError
        If an assignment uses a missing dependency, forms a cycle, or
        cannot be evaluated by Xtrack.
    """

    ########################################
    # Get the required data
    ########################################
    parsed_globals              = parsed_lattice_data["globals"]
    parsed_expressions          = parsed_lattice_data["expressions"]
    parsed_expression_line_nos  = parsed_lattice_data["expression_line_numbers"]

    ########################################
    # Convert globals before deferred expressions
    ########################################
    for heading, assignments in (("Global Variable", parsed_globals),
                                 ("Deferred", parsed_expressions)):
        log_section_heading(
            f"Converting {heading} Expressions", mode = "section")

        ########################################
        # Collect and validate dependencies
        ########################################
        available_variables = set(environment.vars.keys()) | assignments.keys()
        parsed_values       = {}
        remaining_variables = {}
        missing_references  = []
        source_descriptions = {}

        for variable_name, expression in assignments.items():
            value = parse_expression(expression)
            parsed_values[variable_name] = value

            line_no      = parsed_expression_line_nos.get(variable_name)
            source_label = (heading.lower() if line_no is None
                            else f"line {line_no}:")
            source_descriptions[variable_name] = (
                f'{source_label} "{variable_name} = {expression}"')

            references = set()
            if isinstance(value, str):
                references = {
                    match["variable"]
                    for match in EXPRESSION_TOKEN_PATTERN.finditer(value)
                    if match["variable"]}
            missing_variable_names = sorted(references - available_variables)
            if missing_variable_names:
                missing_references.append(
                    f"{source_descriptions[variable_name]} references "
                    f"{', '.join(missing_variable_names)}")
            remaining_variables[variable_name] = references & assignments.keys()

        if missing_references:
            raise ValueError("Missing references in SAD lattice.\n"
                             + "\n".join(missing_references))

        ########################################
        # Order expressions by their dependencies
        ########################################
        conversion_order = []
        while remaining_variables:
            remaining_names      = set(remaining_variables)
            ready_variable_names = [
                variable_name
                for variable_name, dependencies in remaining_variables.items()
                if dependencies.isdisjoint(remaining_names)]
            if not ready_variable_names:
                # Every remaining variable still has a remaining dependency.
                reference_chain     = []
                unresolved_variable = next(iter(remaining_variables))
                while unresolved_variable not in reference_chain:
                    reference_chain.append(unresolved_variable)
                    dependencies        = remaining_variables[
                        unresolved_variable]
                    unresolved_variable = min(dependencies & remaining_names)

                cycle_start = reference_chain.index(unresolved_variable)
                cycle       = reference_chain[cycle_start:]
                details     = "\n".join(source_descriptions[name]
                                        for name in cycle)
                cycle_names = " -> ".join(cycle + [unresolved_variable])
                raise ValueError(
                    f"Expression cycle in SAD lattice. {cycle_names}\n"
                    f"{details}")
            conversion_order.extend(ready_variable_names)
            for name in ready_variable_names:
                del remaining_variables[name]

        ########################################
        # Register expressions in Xtrack
        ########################################
        for name in conversion_order:
            try:
                environment[name] = parsed_values[name]
            except Exception as error:
                raise ValueError(
                    f"Could not evaluate expression in SAD lattice. "
                    f"{source_descriptions[name]}\n{error}") from error

        logger.info(f"Converted {len(conversion_order)} "
                    f"{heading.lower()} expressions")
