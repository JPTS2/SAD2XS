"""
================================================================================
SAD File Parser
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
import re

import xtrack as xt
import numpy as np

from ..config import PROTECTED_ELEMENT_NAMES
from ..types import ConfigLike
from ..helpers import log_section_heading

logger  = logging.getLogger(__name__)

################################################################################
# Element Body Splitting
################################################################################

def _split_element_bodies(element_section: str, line_no: int | None = None) -> list[str]:
    """
    Split a raw element section into individual element definition strings.

    Correctly handles nested parentheses in parameter values. Each
    element definition has the form `NAME=(param1 param2 ...)`. A naive
    split on `)` breaks when a parameter value itself contains
    parentheses -- e.g. `SQRT(L0)` or `(L0 + DL) / 2`. This function
    tracks parenthesis depth and only treats a `)` as a definition
    boundary when it closes the outermost wrapper, i.e. when depth
    returns to zero.

    Parameters
    ----------
    element_section : str
        Raw text of a single element-type section (e.g. all `QUAD`
        definitions concatenated together).
    line_no : int or None, optional
        Source line number the section starts on, used only to prefix
        error messages. Defaults to None.

    Returns
    -------
    list of str
        One string per element definition, e.g.
        ``[`d1=(l=sqrt(l0))`, `d2=(l=1.0)`]`` for the input
        ``` d1=(l=sqrt(l0)) d2=(l=1.0)```.

    Raises
    ------
    ValueError
        If a closing `)` has no matching `(`.
    """
    element_definitions = []
    current_definition  = []
    paren_depth         = 0
    line_prefix         = f"line {line_no}: " if line_no is not None else ""

    for char in element_section:
        if char == "(":
            paren_depth += 1
        elif char == ")":
            paren_depth -= 1
            if paren_depth < 0:
                raise ValueError(
                    f"""{line_prefix}Malformed element definition — closing ")" has """
                    f"""no matching "(": "{element_section.strip()}\"""")
            if paren_depth == 0:
                current_definition.append(char)
                element_definitions.append("".join(current_definition).strip())
                current_definition = []
                continue
        current_definition.append(char)

    return [defn for defn in element_definitions if defn.strip()]


################################################################################
# Deferred Expression Tokens
################################################################################
# Matches plain decimal/exponential numeric literals only (e.g. "1.0", "-.5",
# "1.0e9"), never bare words like "inf"/"nan" that Python's float() would
# otherwise silently accept as floating-point special values.
NUMERIC_LITERAL_PATTERN = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


# Consume numbers and function names before capturing variable names.
EXPRESSION_TOKEN_PATTERN = re.compile(
    rf"{NUMERIC_LITERAL_PATTERN.pattern}"
    r"|[a-z_.][a-z0-9_.%]*\s*(?=\()"
    r"|(?P<variable>[a-z_.][a-z0-9_.%]*)",
    re.IGNORECASE)


################################################################################
# Element Parameter Parsing
################################################################################
ELEMENT_PARAMETER_PATTERN = re.compile(r"(?<!\S)([a-z][a-z0-9_]*)\s*=")

def split_element_parameters(ele_vars: str) -> list[tuple[str, str]]:
    """
    Split an element parameter string into complete name/value pairs.

    SAD element values can be arithmetic expressions containing spaces.
    Splitting the whole parameter string on whitespace would break
    expressions such as ``l=l0 + dl``. This function instead splits at
    parameter assignments (an identifier followed by `=`).

    Parameters
    ----------
    ele_vars : str
        The element's raw parameter text, e.g. ``"l=1.0 k1=k0 + dl"``.

    Returns
    -------
    list of tuple of (str, str)
        `(name, value)` pairs in the order they appear.

    Raises
    ------
    ValueError
        If `ele_vars` is non-empty but contains no `name = value`
        assignment, or if a parameter has no value after its `=`.
    """
    parameters = []
    matches = list(ELEMENT_PARAMETER_PATTERN.finditer(ele_vars))

    if len(matches) == 0:
        if ele_vars.strip():
            raise ValueError(
                f"Error parsing element variables: {ele_vars}. "
                """Expected one or more "name = value" assignments.""")
        return parameters

    for index, match in enumerate(matches):
        var_name    = match.group(1)
        value_start = match.end()
        value_end   = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(ele_vars))

        var_value = ele_vars[value_start:value_end].strip()
        if len(var_value) == 0:
            raise ValueError(
                f"Error parsing element variable: {var_name}. "
                """Expected a value after "=".""")

        parameters.append((var_name, var_value))

    return parameters

################################################################################
# Scalar Global Extraction
################################################################################
def _extract_scalar_global(section: str, keyword: str) -> str:
    """
    Strip a scalar global's keyword and formatting from its section.

    Removes `keyword` and all whitespace/assignment characters, leaving
    the bare value text (e.g. `momentum = 1.0 gev` with keyword
    `momentum` -> `1.0gev`).

    Parameters
    ----------
    section : str
        The raw global-declaration section text.
    keyword : str
        The global's keyword to strip (e.g. "momentum", "mass").

    Returns
    -------
    str
        The bare value text, with `keyword` and all whitespace/`=`
        characters removed.
    """
    value = section
    value = value.replace(keyword, "")
    value = value.replace("\n", "")
    value = value.replace("\t", "")
    value = value.replace(" ", "")
    value = value.replace("=", "")
    return value

################################################################################
# Electron Volt Conversion
################################################################################
def ev_text_to_float(value_in_ev: str) -> float | None:
    """
    Convert a SAD energy value string to a float, in eV.

    Recognises the "kev"/"mev"/"gev"/"tev"/"ev" unit suffixes SAD allows
    on MOMENTUM/MASS declarations; a bare numeric string is interpreted
    as already being in eV.

    Parameters
    ----------
    value_in_ev : str
        The energy value text, with or without a unit suffix
        (e.g. "1.0gev", "511000.0").

    Returns
    -------
    float or None
        The value in eV, or None if `value_in_ev` is not a recognised
        numeric/unit form.
    """
    if "kev" in value_in_ev:
        return float(value_in_ev.replace("kev", "")) * 1E3
    elif "mev" in value_in_ev:
        return float(value_in_ev.replace("mev", "")) * 1E6
    elif "gev" in value_in_ev:
        return float(value_in_ev.replace("gev", "")) * 1E9
    elif "tev" in value_in_ev:
        return float(value_in_ev.replace("tev", "")) * 1E12
    elif "ev" in value_in_ev:
        return float(value_in_ev.replace("ev", ""))
    else:
        try:
            return float(value_in_ev)
        except ValueError:
            return None

################################################################################
# Load and Clean Whitespace
################################################################################
def strip_sad_comments(content: str) -> str:
    """
    Remove full-line and inline SAD comments before section splitting.

    SAD comments begin with `!`. Removing comments before splitting
    sections matters because comment text can itself contain semicolons,
    which would otherwise be mistaken for section separators.

    Parameters
    ----------
    content : str
        Raw SAD file content.

    Returns
    -------
    str
        `content` with everything from `!` to the end of each line
        removed.
    """
    cleaned_lines = []
    for line in content.splitlines():
        cleaned_lines.append(line.split("!", 1)[0])

    return "\n".join(cleaned_lines)

def _split_sections_with_line_numbers(content: str) -> list[tuple[int, str]]:
    """
    Split semicolon-separated SAD content into sections with line numbers.

    Pairs each section with the source line number it starts on, so that
    later parse errors can cite exactly where in the file they occurred.

    Parameters
    ----------
    content : str
        Comment-stripped SAD file content.

    Returns
    -------
    list of tuple of (int, str)
        `(first_line_no, section_text)` pairs, in file order.
    """
    def _append_section(text: str, first_line_no: int) -> None:
        """
        Record one section, adjusting for newlines carried over from the
        previous section's terminator.

        Parameters
        ----------
        text : str
            The section's raw text, possibly starting with newline(s)
            left over from the previous section's `;` terminator.
        first_line_no : int
            The line number of the `;` (or file start) that began this
            section.
        """
        # `text` may begin with newlines carried over from the previous
        # section's terminator — count them so the reported line matches
        # where the section's own text actually begins, not one line early.
        leading_newlines = len(text) - len(text.lstrip("\n"))
        sections.append((first_line_no + leading_newlines, text))

    sections    = []
    line_no     = 1
    start_line  = 1
    chunk       = []

    for char in content:
        if char == ";":
            _append_section("".join(chunk), start_line)
            chunk       = []
            start_line  = line_no
            continue
        chunk.append(char)
        if char == "\n":
            line_no += 1

    _append_section("".join(chunk), start_line)

    return sections

def load_and_clean_whitespace(sad_lattice_path: str) -> list[tuple[int, str]]:
    """
    Load a SAD file and normalise it into semicolon-delimited sections.

    Strips comments, lowercases all text, collapses redundant whitespace
    around `=`, `(`, `)`, and unit suffixes ("rad"/"deg"), then splits
    the result into sections, one per semicolon-terminated statement.

    Parameters
    ----------
    sad_lattice_path : str
        Path to the SAD lattice file.

    Returns
    -------
    list of tuple of (int, str)
        `(line_no, section_text)` pairs, as returned by
        `_split_sections_with_line_numbers`.
    """
    ############################################################################
    # Load SAD File to Python
    ############################################################################
    with open(sad_lattice_path, "r", encoding = "utf-8") as sad_file:
        content = sad_file.read()

    ############################################################################
    # Remove comments before section splitting
    ############################################################################
    content = strip_sad_comments(content)

    ############################################################################
    # Convert Overall Formatting to Xsuite Style
    ############################################################################

    ########################################
    # Make naming lowercase
    ########################################
    content = content.lower()

    ########################################
    # Correct Formatting Issues
    ########################################
    while " =" in content:
        content = content.replace(" =", "=")
    while "= " in content:
        content = content.replace("= ", "=")
    while "( " in content:
        content = content.replace("( ", "(")
    while " )" in content:
        content = content.replace(" )", ")")
    while "  " in content:
        content = content.replace("  ", " ")

    ########################################
    # Angle Handling
    ########################################
    # Collapse " deg" / " rad" only when they are unit suffixes on a number,
    # not when "deg" or "rad" begins a parameter name (e.g. "radius", "degree").
    # The negative lookahead (?![a-z]) ensures we only match " rad" / " deg"
    # when the next character is NOT a letter — i.e. only at end-of-token.
    # A plain str.replace(" rad", "rad") would corrupt "3 radius" → "3radius",
    # which the element splitter then fails to parse correctly.
    content     = re.sub(r" deg(?![a-z])", "deg", content)
    content     = re.sub(r" rad(?![a-z])", "rad", content)

    ########################################
    # Split the file into sections
    ########################################
    # Semicolons are used to separate element sections. Track the original
    # source line each section starts on so parse errors can cite it.
    sections    = _split_sections_with_line_numbers(content)

    ########################################
    # Return the section information
    ########################################
    return sections

################################################################################
# Parsing Function
################################################################################
def parse_sad_file(
        sad_lattice_path:               str,
        config:                         ConfigLike,
        install_apertures_as_markers:   bool        = False) -> dict:
    """
    Parse a SAD lattice file into a structured, converter-ready dictionary.

    Loads and cleans the raw text, then extracts global parameters
    (MOMENTUM/MASS/CHARGE/FSHIFT), LINE definitions, element definitions
    (grouped by SAD element type), and deferred (symbolic) expressions.
    SAD's own commands (ON/OFF, FFS) are recognised and dropped, since
    sad2xs already knows which line to convert from `line_name` rather
    than from SAD's interactive command state.

    Missing MOMENTUM/MASS/CHARGE each fall back to `config`'s
    `ref_particle_p0c`/`ref_particle_mass0`/`ref_particle_q0` where
    available. Unlike MASS (defaults to the electron mass) and CHARGE
    (defaults to +1), MOMENTUM has no further default: it raises if
    absent from both the file and `config`.

    Parameters
    ----------
    sad_lattice_path : str
        Path to the SAD lattice file.
    config : ConfigLike
        Converter configuration, supplying the allowed element-type set
        and any reference-particle fallback values.
    install_apertures_as_markers : bool, optional
        If True, allow an APERT element and a MARK element to share a
        name (the merge itself happens downstream in
        `sad2xs.main.convert_sad_to_xsuite`). Defaults to False.

    Returns
    -------
    dict
        Keys: "globals" (mass0/p0c/q0/fshift), "lines" (name -> ordered
        element-name list), "elements" (element type -> {name: {param:
        value}}), "expressions" (deferred-expression name -> value or
        expression string), "expression_line_numbers" (name -> source
        line number).

    Raises
    ------
    ValueError
        If a SAD function definition (`:=`) is found, a LINE or element
        definition is malformed, an element name collides with a
        protected name or a different element type, or no momentum is
        available from either the file or `config`.
    """

    ############################################################################
    # Setup
    ############################################################################
    parsed_sections                 = []

    cleaned_globals                 = {}
    cleaned_elements                = {}
    cleaned_expressions             = {}
    cleaned_expression_line_numbers = {}
    cleaned_lines                   = {}

    ############################################################################
    # Load lattice and clean whitespace
    ############################################################################
    log_section_heading("Loading and Cleaning SAD File", mode = "section")

    sad_sections = load_and_clean_whitespace(sad_lattice_path)

    ############################################################################
    # Clean each different section of the file
    ############################################################################
    log_section_heading("Cleaning Element Sections", mode = "section")

    for line_no, section in sad_sections:
        current_section = section

        ########################################
        # Remove Commented Lines
        ########################################
        comment_removed_section = []
        for line in current_section.split("\n"):
            if not line.startswith("!"):
                # Lines that do contain content to pass
                if "!" in line:
                    # Trim lines that have comment part way through
                    line = line.split("!")[0]
                comment_removed_section.append(line)
            else:
                # Lines that are only comments
                continue
        current_section = "\n".join(comment_removed_section)

        ########################################
        # Strip newlines and whitespace
        ########################################
        current_section = current_section.strip()

        ########################################
        # Remove Empty Sections
        ########################################
        if len(current_section) == 0:
            continue

        ########################################
        # Output the cleaned section
        ########################################
        parsed_sections.append((line_no, current_section))

    ############################################################################
    # Remove SAD simulation commands
    ############################################################################
    # e.g. on rad, on cod, ffs use = ring, ffs[calc; go;]...
    for line_no, section in parsed_sections[:]:
        section_command = section.split()[0]

        if section_command == "on":
            parsed_sections.remove((line_no, section))
            continue

        if section_command == "off":
            parsed_sections.remove((line_no, section))
            continue

        # FFS is SAD's own interactive command interpreter (USE, CALCULATE,
        # GO, etc.) — sad2xs already knows which line to convert from its own
        # explicit line_name argument, so any FFS command is simulation-only
        # and safe to drop. Matches bare `ffs;`, `ffs use = ring`, and the
        # bracketed `ffs[...]` command-string form.
        if section_command == "ffs" or section_command.startswith("ffs["):
            parsed_sections.remove((line_no, section))
            continue

    ############################################################################
    # Global Variables
    ############################################################################
    log_section_heading("Parsing Global Variables", mode = "section")

    for line_no, section in parsed_sections[:]:
        section_command = section.split()[0]

        ########################################
        # Momentum
        ########################################
        if section_command.split("=")[0] == "momentum":
            cleaned_globals["p0c"] = ev_text_to_float(
                _extract_scalar_global(section, "momentum"))
            parsed_sections.remove((line_no, section))
            continue

        ########################################
        # Mass
        ########################################
        if section_command.split("=")[0] == "mass":
            cleaned_globals["mass0"] = ev_text_to_float(
                _extract_scalar_global(section, "mass"))
            parsed_sections.remove((line_no, section))
            continue

        ########################################
        # Charge
        ########################################
        if section_command.split("=")[0] == "charge":
            cleaned_globals["q0"] = float(_extract_scalar_global(section, "charge"))
            parsed_sections.remove((line_no, section))
            continue

        ########################################
        # Frequency Shift
        ########################################
        if section_command.split("=")[0] == "fshift":
            cleaned_globals["fshift"] = float(_extract_scalar_global(section, "fshift"))
            parsed_sections.remove((line_no, section))
            continue

    ############################################################################
    # Lines
    ############################################################################
    log_section_heading("Parsing Lines", mode = "section")

    for line_no, section in parsed_sections[:]:
        section_command = section.split()[0]

        if section_command.startswith("line"):

            line_section    = section
            line_section    = line_section.replace("\n", " ")
            line_section    = line_section.replace("\t", " ")
            while "  " in line_section:
                line_section = line_section.replace("  ", " ")

            ########################################
            # Validate LINE parentheses
            ########################################
            open_count  = line_section.count("(")
            close_count = line_section.count(")")
            if open_count != close_count:
                raise ValueError(
                    f"line {line_no}: Malformed LINE definition — unmatched "
                    f"parentheses ({open_count} opening, {close_count} closing): "
                    f"""\"{line_section.strip()}\"""")

            depth = 0
            for character in line_section:
                if character == "(":
                    depth += 1
                    if depth > 1:
                        raise ValueError(
                            f"line {line_no}: Malformed LINE definition -- "
                            "nested parentheses are not supported by SAD: "
                            f"""\"{line_section.strip()}\"""")
                elif character == ")":
                    depth -= 1
                    if depth < 0:
                        raise ValueError(
                            f"line {line_no}: Malformed LINE definition -- "
                            "closing parenthesis precedes opening parenthesis: "
                            f"""\"{line_section.strip()}\"""")

            ########################################
            # Split into lines by closing bracket
            ########################################
            lines   = line_section.split(")")

            ########################################
            # Process each line
            ########################################
            for line in lines:
                line = line.strip()
                if not line:
                    continue

                if line.startswith("line "):
                    line = line[5:]

                if "=" in line:
                    line_name, line_content = line.split("=", 1)
                    if "=" in line_content:
                        raise ValueError(
                            f"line {line_no}: Malformed LINE definition — "
                            f"""multiple "=" found: "{line.strip()}\"""")
                elif "(" in line:
                    line_name, line_content = line.split("(", 1)
                else:
                    continue

                # Remove whitespace and parentheses
                line_name       = line_name.replace(" ", "")
                line_content    = line_content.replace("(", "")
                line_content    = line_content.replace("\n", " ")
                line_content    = line_content.replace("\t", " ")

                # SAD reads "- QF" as "-QF".
                line_content    = line_content.replace("- ", "-")
                line_content    = line_content.replace(",", " ")

                # Remove the whitespace around the repetition "*"
                line_content    = re.sub(r"\s*\*\s*", "*", line_content)

                # Separate N*ELE into N repetitions of ELE
                line_elements = []
                for element in line_content.split():

                    # Repeated elements take the form N*NAME
                    if "*" not in element:
                        name = element.lstrip("-")
                        if not name:
                            raise ValueError(
                                f"line {line_no}: Malformed LINE definition -- "
                                "expected a name after the reversal signs in "
                                f"{element!r}.")
                        # Each pair of minus signs cancels in SAD.
                        n_signs = len(element) - len(name)
                        sign    = "-" if n_signs % 2 else ""
                        line_elements.append(f"{sign}{name}")
                        continue

                    # A "*" in a LINE is only ever a repetition count, so
                    # anything else is malformed: docs/reference/sad-behaviour.md
                    repetition  = re.match(
                        r"^(-*)([1-9]\d*)\*(-*)([^*-][^*]*)$", element)
                    if repetition is None:
                        raise ValueError(
                            f"line {line_no}: Malformed LINE definition -- "
                            f"expected a repetition of the form \"N*NAME\": "
                            f'''"{element}".''')

                    count_sign, count, name_sign, name = repetition.groups()

                    # -1 * -NAME becomes NAME not -NAME
                    n_signs = len(count_sign) + len(name_sign)
                    sign    = "-" if n_signs % 2 else ""
                    line_elements.extend([f"{sign}{name}"] * int(count))

                cleaned_lines[line_name] = line_elements

            parsed_sections.remove((line_no, section))
            continue

    ############################################################################
    # Elements
    ############################################################################
    log_section_heading("Parsing Elements", mode = "section")

    for line_no, section in parsed_sections[:]:
        section_command = section.split()[0]

        if section_command in config.SAD_ALLOWED_ELEMENTS:
            section_dict    = {}

            ########################################
            # Convert to Dictionary Style
            ########################################
            element_section = section
            element_section = element_section.removeprefix(section_command)
            element_section = element_section.replace("\n ", " ")
            element_section = element_section.replace(" \n", " ")
            element_section = element_section.replace("\n", " ")
            element_section = element_section.replace("\t", " ")
            ########################################
            # Split the section into elements
            ########################################
            elements    = _split_element_bodies(element_section, line_no)

            ########################################
            # Process each element
            ########################################
            for element in elements:
                ele_dict    = {}

                while element.startswith(" "):
                    element = element[1:]

                if len(element) == 0:
                    continue

                ########################################
                # Split the name and variables
                ########################################
                ele_name, ele_vars = element.split("(", 1)

                ########################################
                # Handle the element name
                ########################################
                ele_name    = ele_name.replace(" ", "")
                ele_name    = ele_name.replace("=", "")

                if ele_name in PROTECTED_ELEMENT_NAMES:
                    raise ValueError(
                        f"""line {line_no}: Element name "{ele_name}" collides with """
                        f"a protected SAD2XS reserved name. Choose a different "
                        f"element name.")

                ########################################
                # Handle the element variables
                ########################################
                # The depth-aware split guarantees the body ends with the outer
                # closing `)` — strip exactly that one character.
                ele_vars    = ele_vars[:-1]
                ele_vars    = ele_vars.replace("\n", "")
                while "= " in ele_vars:
                    ele_vars    = ele_vars.replace("= ", "=")

                ########################################
                # Process data in each element
                ########################################
                try:
                    element_parameters = split_element_parameters(ele_vars)
                except ValueError as exc:
                    raise ValueError(f"line {line_no}: {exc}") from exc

                for var_name, var_value in element_parameters:

                    ########################################
                    # Angle handling
                    ########################################
                    # Use endswith to avoid matching "deg"/"rad" embedded in
                    # parameter names (e.g. "degree", "radius", "gradient").
                    if var_value.endswith("deg"):
                        var_value = np.deg2rad(float(var_value[:-3]))
                    elif var_value.endswith("rad"):
                        var_value = float(var_value[:-3])

                    try:
                        var_value = float(var_value)
                        ele_dict[var_name] = var_value
                    except ValueError:
                        ele_dict[var_name] = var_value

                for other_type, other_dict in cleaned_elements.items():
                    if other_type != section_command and ele_name in other_dict:
                        # APERT+MARK sharing a name is valid when
                        # install_apertures_as_markers=True — the merge is
                        # handled downstream in main.py after parsing.
                        if (install_apertures_as_markers
                                and {other_type, section_command} == {"apert", "mark"}):
                            continue
                        raise ValueError(
                            f"""line {line_no}: Element name "{ele_name}" is """
                            f"""already defined as a "{other_type}" element. SAD """
                            f"does not allow reusing element names across "
                            f"different element types.")

                # Same-type redefinition follows SAD semantics: later wins
                if (ele_name in section_dict
                        or ele_name in cleaned_elements.get(section_command, {})):
                    logger.debug(
                        f"line {line_no}: Element {ele_name} redefined: "
                        "using the later definition")

                section_dict[ele_name] = ele_dict

            ########################################
            # Add elements
            ########################################
            if section_command in cleaned_elements:
                cleaned_elements[section_command].update(section_dict)
            else:
                cleaned_elements[section_command] = section_dict

            parsed_sections.remove((line_no, section))
            continue

    ############################################################################
    # Deferred expressions
    ############################################################################
    log_section_heading("Parsing Deferred Expressions", mode = "section")

    ########################################
    # Collect assignments
    ########################################
    assignments             = []
    last_assignment_indices = {}
    variables_to_reassign   = set()
    for line_no, section in parsed_sections[:]:

        ########################################
        # If no equals sign, skip the section
        ########################################
        if "=" not in section:
            logger.warning(
                f"line {line_no}: Unknown section skipped during parsing: "
                f"{section.strip()!r}")

            parsed_sections.remove((line_no, section))
            continue

        ########################################
        # Reject SAD function definitions
        ########################################
        # Rejected explicitly on `:=`, rather than silently misparsed as a
        # garbage deferred expression.
        if ":=" in section:
            raise ValueError(
                f"""line {line_no}: SAD function definitions ("name[args] := """
                f"""expression") are not supported: "{section.strip()}\".""")

        ########################################
        # Split information based on the equals sign
        ########################################
        try:
            variable_name, expression = section.split("=")
            expression = " ".join(expression.split())
        except ValueError:
            raise ValueError(
                f"line {line_no}: Error parsing section: {section}. "
                """Expected format "name = expression".""")

        ########################################
        # Record which variables are reassigned
        ########################################
        # Track the last write so earlier reads can keep their value.
        assignment_index = len(assignments)
        if variable_name in last_assignment_indices:
            variables_to_reassign.add(variable_name)
        last_assignment_indices[variable_name] = assignment_index
        assignments.append((variable_name, expression, line_no))

    ########################################
    # Resolve assignments in source order
    ########################################
    for assignment_index, assignment in enumerate(assignments):
        variable_name, expression, line_no = assignment

        ########################################
        # Convert numeric literals
        ########################################
        if NUMERIC_LITERAL_PATTERN.fullmatch(expression):
            expression = float(expression)
        elif variables_to_reassign:

            ########################################
            # Preserve earlier assignments
            ########################################
            # An alias can still refer to a variable reassigned later.
            substitutions         = {}
            remaining_expressions = [(variable_name, expression)]
            while remaining_expressions:
                earlier_variable, earlier_value = remaining_expressions[-1]
                matches = (EXPRESSION_TOKEN_PATTERN.finditer(earlier_value)
                           if isinstance(earlier_value, str) else ())
                for match in matches:
                    reference_name = match["variable"]
                    if (reference_name in cleaned_expressions
                            and reference_name not in substitutions):
                        # Keep cycles symbolic so the converter can report them.
                        substitutions[reference_name] = reference_name
                        reference_value = cleaned_expressions[reference_name]
                        remaining_expressions.append(
                            (reference_name, reference_value))
                        break
                else:
                    remaining_expressions.pop()
                    resolved_value = earlier_value
                    if isinstance(earlier_value, str):
                        resolved_value = EXPRESSION_TOKEN_PATTERN.sub(
                            lambda match: substitutions.get(
                                match["variable"], match[0]),
                            earlier_value)
                    if not remaining_expressions:
                        expression = resolved_value
                    elif (earlier_variable in variables_to_reassign
                          or resolved_value != earlier_value):
                        substitutions[earlier_variable] = (
                            f"({resolved_value})")

        ########################################
        # Store the expression and source line
        ########################################
        cleaned_expressions[variable_name]             = expression
        cleaned_expression_line_numbers[variable_name] = line_no
        # Reads after the last assignment can stay linked to this name.
        if assignment_index == last_assignment_indices[variable_name]:
            variables_to_reassign.discard(variable_name)

    ############################################################################
    # Address missing momentum and mass and charge
    ############################################################################
    if "mass0" not in cleaned_globals and config.ref_particle_mass0 is None:
        cleaned_globals["mass0"] = xt.ELECTRON_MASS_EV
        logger.warning(
            "No mass found in SAD file or function input: using electron mass")
    if "mass0" not in cleaned_globals:
        cleaned_globals["mass0"] = config.ref_particle_mass0
        logger.info("No mass found in SAD file: using user provided value")
    elif "mass0" in cleaned_globals and config.ref_particle_mass0 is not None:
        cleaned_globals["mass0"] = config.ref_particle_mass0
        logger.warning(
            "Mass found in both SAD file and function input: "
            "using user provided value")

    if "p0c" not in cleaned_globals and config.ref_particle_p0c is None:
        raise ValueError("No momentum found in SAD file or function input")
    if "p0c" not in cleaned_globals:
        cleaned_globals["p0c"] = config.ref_particle_p0c
        logger.info("No momentum found in SAD file: using user provided value")
    elif "p0c" in cleaned_globals and config.ref_particle_p0c is not None:
        cleaned_globals["p0c"] = config.ref_particle_p0c
        logger.warning(
            "Momentum found in both SAD file and function input: "
            "using user provided value")

    if "q0" not in cleaned_globals and config.ref_particle_q0 is None:
        cleaned_globals["q0"]   = +1
        logger.warning(
            "No charge found in SAD file or function input: using charge of +e")
    if "q0" not in cleaned_globals:
        cleaned_globals["q0"] = config.ref_particle_q0
        logger.info("No charge found in SAD file: using user provided value")
    elif "q0" in cleaned_globals and config.ref_particle_q0 is not None:
        cleaned_globals["q0"] = config.ref_particle_q0
        logger.warning(
            "Charge found in both SAD file and function input: "
            "using user provided value")

    if cleaned_globals["q0"] == 0:
        raise ValueError(
            "Reference particle charge (q0) is 0. A neutral reference "
            "particle is not physically meaningful for SAD2XS conversion.")

    if "fshift" not in cleaned_globals:
        cleaned_globals["fshift"]   = 0.0
        logger.info(
            "No fshift found in SAD file or function input: using fshift of 0.0")

    ############################################################################
    # Return the Parsed Data
    ############################################################################
    parsed_lattice_data = {
        "globals":                     cleaned_globals,
        "lines":                       cleaned_lines,
        "elements":                    cleaned_elements,
        "expressions":                 cleaned_expressions,
        "expression_line_numbers":     cleaned_expression_line_numbers}

    n_element_definitions = sum(
        len(family) for family in cleaned_elements.values())
    logger.info(
        f"Parsed {n_element_definitions} element definitions across "
        f"{len(cleaned_elements)} families, {len(cleaned_lines)} lines, "
        f"{len(cleaned_expressions)} deferred expressions")

    return parsed_lattice_data
