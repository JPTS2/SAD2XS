"""
================================================================================
Configuration Defaults
================================================================================
SAD2XS: The unofficial Strategic Accelerator Design (SAD) to Xsuite converter

This file is part of the SAD2XS project, licensed under the Apache License Version 2.0.
See LICENSE for details.

Authors:    John P. T. Salvesen
Email:      john.salvesen@cern.ch
Date:       2026-12-19
================================================================================
"""

################################################################################
# Required Modules
################################################################################
from dataclasses import dataclass, field

################################################################################
# Protected Names
################################################################################

########################################
# Variable names used for conversion
########################################
# These names are used to store reference particle information during translation.
# Rejected as SAD element names: SAD accepts them, but one would overwrite the variable.
PROTECTED_ELEMENT_NAMES: frozenset[str] = frozenset({"mass0", "p0c", "q0"})

########################################
# Generated Line Suffixes
########################################
# Suffixes SAD2XS appends when it invents a line name
# Ugly by design: "_compound" or "_reversed" could collide with a real subline name
# Never emitted to the writer, but used to find generated lines later in the pipeline.
COMPOUND_LINE_SUFFIX:   str = "_sad2xscompound"
REVERSED_LINE_SUFFIX:   str = "_sad2xsrev"

################################################################################
# Config Dataclass
################################################################################
@dataclass
class Config:
    """
    Default configuration settings for the SAD to XSuite converter.
    """

    ############################################################################
    # Hidden Flags
    ############################################################################
    # _verbose=True is shorthand for sad2xs.set_log_level("info")
    _verbose:                       bool            = False
    _test_mode:                     bool            = False
    _replace_repeated_elements:     bool            = True
    _install_offset_markers:        bool            = True
    _import_sad_bend_fringes:       bool            = True
    _import_sad_quad_fringes:       bool            = True
    _import_sad_mult_fringes:       bool            = True

    ############################################################################
    # Constants
    ############################################################################

    ########################################
    # ASCII Art
    ########################################
    ASCII_LOGO:                     str             = """
################################################################################
················································································
········###############···············###············##################·········
·····###···············###·········###···###·········###···············###······
·····###························###·········###······###···············###······
········###############······###···············###···###···············###······
·······················###···#####################···###···············###······
·····###···············###···###···············###···###···············###······
········###############······###···············###···##################·········
················································································
································###############·································
·····························###···············###······························
···············································###······························
································###############·································
·····························###················································
·····························###················································
·····························#####################······························
················································································
··················###···············###······###############····················
·····················###·········###······###···············###·················
························###···###·········###···································
···························###···············###############····················
························###···###···························###·················
·····················###·········###······###···············###·················
··················###···············###······###############····················
················································································
################################################################################
# SAD2XS: The Unnofficial Sad to Xsuite Converter
################################################################################
"""

    ########################################
    # Allowed SAD element Types
    ########################################
    SAD_ALLOWED_ELEMENTS:           set[str]        = field(
        default_factory = lambda: {
            "drift",
            "bend", "quad", "sext", "oct", "mult", "sol",
            "cavi", "apert", "coord",
            "mark", "moni", "beambeam", "map"})

    ########################################
    # Reference Particle Defaults
    ########################################
    ref_particle_mass0:             float | None    = None
    ref_particle_q0:                float | None    = None
    ref_particle_p0c:               float | None    = None

    ########################################
    # Coordinate Transform Conventions
    ########################################
    COORD_SIGNS:                    dict[str, int]  = field(
        default_factory = lambda: {
        "dx":         +1,
        "dy":         +1,
        "chi1":       -1,
        "chi2":       +1,
        "chi3":       -1})

    ########################################
    # Coordinate Transformation Tolerances
    ########################################
    TRANSFORM_SHIFT_TOL:            float           = 1E-12
    TRANSFORM_ROT_TOL:              float           = 1E-12

    ########################################
    # Multipole order
    ########################################
    MAX_KNL_ORDER:                  int             = 20
    KNL_ZERO_TOL:                   float           = 1E-12

    ########################################
    # Simplify Multipoles to relevant elements (quad, sext, oct)
    ########################################
    SIMPLIFY_MULTIPOLES:            bool            = True

    ########################################
    # Element Modelling Constants
    ########################################
    MODEL_DRIFT:                    str             = "exact"
    MODEL_BEND:                     str             = "bend-kick-bend"
    MODEL_QUAD:                     str             = "mat-kick-mat-exact"
    MODEL_SEXT:                     str             = "mat-kick-mat-exact"
    MODEL_OCT:                      str             = "mat-kick-mat-exact"
    MODEL_MULT:                     str             = "mat-kick-mat-exact"
    MODEL_CAVI:                     str             = "drift-kick-drift-exact"

    INTEGRATOR_BEND:                str             = "uniform"
    INTEGRATOR_QUAD:                str             = "yoshida-6"
    INTEGRATOR_SEXT:                str             = "yoshida-6"
    INTEGRATOR_OCT:                 str             = "yoshida-6"
    INTEGRATOR_MULT:                str             = "yoshida-6"
    INTEGRATOR_SOL:                 str             = "yoshida-6"
    INTEGRATOR_CAVI:                str             = "yoshida-6"

    N_INTEGRATOR_KICKS_BEND:        int             = 20
    N_INTEGRATOR_KICKS_QUAD:        int             = 14
    N_INTEGRATOR_KICKS_SEXT:        int             = 14
    N_INTEGRATOR_KICKS_OCT:         int             = 14
    N_INTEGRATOR_KICKS_MULT:        int             = 14
    N_INTEGRATOR_KICKS_SOL:         int             = 14

    ABSOLUTE_TIME_CAVI:             bool            = False

    N_SLICES_MULT_RF:               int             = 10

    EDGE_MODEL_BEND:                str             = "full"
    EDGE_MODEL_QUAD:                str             = "full"

    ########################################
    # Output Writer Constants
    ########################################
    OUTPUT_STRING_SEP:              int             = 24
    OUTPUT_STRING_LENGTH:           int             = 80
    ALLOWED_ELEMENTS:               set[str]        = field(
        default_factory = lambda: {
        "Marker", "Drift",
        "Bend", "Quadrupole", "Sextupole", "Octupole", "Multipole",
        "MultipoleEdge",
        "UniformSolenoid",
        "Cavity", "Translation", "TimeDelay", "Rotation",
        "LimitEllipse", "LimitRect", "LimitRectEllipse",
        "FirstOrderTaylorMap", "SecondOrderTaylorMap"})

    ########################################
    # Marker Insertion Tolerance
    ########################################
    MARKER_INSERTION_TOLERANCE:     float           = 1E-9

    ########################################
    # Element Length Precision
    ########################################
    # Minimum absolute nonzero concrete element length; exactly zero is thin.
    MAGNET_LENGTH_PRECISION:        float           = 1E-9
