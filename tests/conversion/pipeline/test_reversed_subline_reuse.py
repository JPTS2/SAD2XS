"""
================================================================================
Tests for reuse of a reversed subline referenced more than once
================================================================================
SAD2XS: The unofficial Strategic Accelerator Design (SAD) to Xsuite converter

This file is part of the SAD2XS project, licensed under the Apache License Version 2.0.
See LICENSE for details.

Authors:    John P. T. Salvesen
Email:      john.salvesen@cern.ch
Date:       2026-09-07
================================================================================
"""
################################################################################
# Required Packages
################################################################################
import pytest

import sad2xs as s2x

################################################################################
# Lattice
################################################################################
# The forward and reversed references both precede SUB's declaration.
# The two reversed references must reuse the same reversed line.
REPEATED_REVERSED_SUBLINE_LATTICE = """\
MOMENTUM    = 1.0 GEV;

DRIFT       D1      = (L = 1.0)
            D2      = (L = 2.0);

QUAD        Q1      = (L = 0.5 K1 = 0.1);
BEND        B1      = (L = 1.0 ANGLE = 0.1 AE1 = 0.02 AE2 = 0.07);

MARK        START   = ()
            END     = ();

LINE        ARC1    = (START -SUB END);
LINE        ARC2    = (START -SUB END);
LINE        ARC3    = (START SUB END);
LINE        SUB     = (D1 Q1 B1 D2);
LINE        AUX     = (START END);
LINE        ARC4    = (-ARC1);
"""

################################################################################
# Reuse Across Two Lines
################################################################################
def test_reversed_subline_referenced_by_two_lines_converts(write_lattice):
    """
    Two lines may each reference the same "-SUBLINE". The second reference
    must reuse the reversed subline built for the first, rather than build a
    second line under the same name.
    """
    lattice_path = write_lattice(
        REPEATED_REVERSED_SUBLINE_LATTICE,
        filename = "repeated_reversed_subline.sad")

    line = s2x.convert_sad_to_xsuite(
        sad_lattice_path  = str(lattice_path),
        line_name         = "ARC1",
        output_directory  = "N/A",
        _verbose          = False,
        _test_mode        = True)

    assert "arc2" in line.env.lines, (
        "Both lines referencing \"-SUB\" should convert. Converted lines: "
        f"{sorted(line.env.lines)}.")
    declared_order = ["sub", "arc1", "arc2", "arc3", "aux"]
    assert [name for name in line.env.lines if name in declared_order] == declared_order


def test_reversed_subline_reused_by_two_lines_keeps_element_order(write_lattice):
    """
    Reusing the reversed subline must not change its contents: both lines
    should contain the subline's elements in reversed order.
    """
    lattice_path = write_lattice(
        REPEATED_REVERSED_SUBLINE_LATTICE,
        filename = "repeated_reversed_subline_order.sad")

    line = s2x.convert_sad_to_xsuite(
        sad_lattice_path  = str(lattice_path),
        line_name         = "ARC1",
        output_directory  = "N/A",
        _verbose          = False,
        _test_mode        = True)

    expected = ["start", "d2", "-b1", "q1", "d1", "end"]

    assert list(line.element_names) == expected, (
        f"\"-SUB\" should expand to {expected[1:-1]}. "
        f"Got: {list(line.element_names)}.")

    assert list(line.env.lines["arc2"].element_names) == expected, (
        "The second line reusing the reversed subline should hold the same "
        f"elements as the first. Got: {list(line.env.lines['arc2'].element_names)}.")

    forward = ["start", "d1", "q1", "b1", "d2", "end"]
    assert list(line.env.lines["arc3"].element_names) == forward
    assert list(line.env.lines["arc4"].element_names) == [
        "end", "d1", "q1", "b1", "d2", "start"], (
        "Reversing ARC1 should restore the original bend and subline order.")


################################################################################
# Cyclic Sublines
################################################################################
def test_cyclic_sublines_report_reference_path(write_lattice):
    """Report the named path that prevents a line from being built."""
    lattice_path = write_lattice(
        """\
        MOMENTUM    = 1.0 GEV;
        LINE        ARC1 = (-ARC2);
        LINE        ARC2 = (ARC1);
        """,
        filename = "cyclic_sublines.sad")

    with pytest.raises(ValueError, match = "Cyclic SAD LINE references: arc1 -> arc2 -> arc1"):
        s2x.convert_sad_to_xsuite(
            sad_lattice_path  = str(lattice_path),
            output_directory  = "N/A",
            _verbose          = False,
            _test_mode        = True)
