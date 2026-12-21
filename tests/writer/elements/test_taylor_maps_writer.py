"""
================================================================================
Tests for Taylor map element writer serialisation
================================================================================
SAD2XS: The unofficial Strategic Accelerator Design (SAD) to Xsuite converter

This file is part of the SAD2XS project, licensed under the Apache License Version 2.0.
See LICENSE for details.

Authors:    John P. T. Salvesen
Email:      john.salvesen@cern.ch
Date:       2026-09-28
================================================================================
"""
################################################################################
# Required Packages
################################################################################
import numpy as np
import pytest
import xtrack as xt

from sad2xs.config import Config
from sad2xs.converter._000_helpers import (
    create_sad_fringe_taylor_map)
from sad2xs.converter._005_line_converter import create_reversed_component
from sad2xs.converter._007_reversals import reverse_line_element_order
from tests.support.writer_helpers import write_and_load as _shared_write_and_load

################################################################################
# Helpers
################################################################################
def _writer_roundtrip(line, tmp_path):
    """
    Write a line using the public SAD2XS writer entry points, reload it in a
    clean Xsuite environment, and return the reloaded line.
    """
    _, reloaded_line = _shared_write_and_load(
        line, tmp_path, output_header = "Taylor map writer test")
    return reloaded_line


def _build_first_order_map_line(length = 0.0, m0 = None, m1 = None, name = "m1"):
    """
    Build a minimal single-FirstOrderTaylorMap Xsuite line with a reference
    particle.
    """
    kwargs = dict(length = length)
    if m0 is not None:
        kwargs["m0"] = m0
    if m1 is not None:
        kwargs["m1"] = m1

    line = xt.Line(
        elements      = [xt.Marker(), xt.FirstOrderTaylorMap(**kwargs), xt.Marker()],
        element_names = ["start", name, "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    return line


def _build_second_order_map_line(
        length = 0.0, k = None, R = None, T = None, name = "m1",
        shift_x = 0.0, shift_y = 0.0, rot_s_rad = 0.0):
    """
    Build a minimal single-SecondOrderTaylorMap Xsuite line with a reference
    particle.
    """
    kwargs = dict(
        length = length, shift_x = shift_x, shift_y = shift_y,
        rot_s_rad = rot_s_rad)
    if k is not None:
        kwargs["k"] = k
    if R is not None:
        kwargs["R"] = R
    if T is not None:
        kwargs["T"] = T

    line = xt.Line(
        elements      = [xt.Marker(), xt.SecondOrderTaylorMap(**kwargs), xt.Marker()],
        element_names = ["start", name, "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    return line


################################################################################
# FirstOrderTaylorMap
################################################################################
def test_first_order_taylor_map_writer_reloads_as_xsuite_first_order_taylor_map(tmp_path):
    """
    A written FirstOrderTaylorMap element should reload as an
    xt.FirstOrderTaylorMap in a clean Xsuite environment.
    """
    original_line = _build_first_order_map_line(m1 = np.eye(6) * 1.1)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert isinstance(reloaded_line["m1"], xt.FirstOrderTaylorMap), (
        "Written FirstOrderTaylorMap element `m1` should reload as "
        f"""xt.FirstOrderTaylorMap. Got: {type(reloaded_line["m1"]).__name__}.""")


def test_first_order_taylor_map_writer_preserves_element_name(tmp_path):
    """
    A written FirstOrderTaylorMap element should appear under its original
    name in the reloaded line.
    """
    original_line = _build_first_order_map_line(name = "fringe_in")
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert "fringe_in" in list(reloaded_line.element_names), (
        "Reloaded line should contain FirstOrderTaylorMap element `fringe_in`. "
        f"Got: {list(reloaded_line.element_names)}.")


def test_first_order_taylor_map_writer_preserves_length(tmp_path):
    """
    A FirstOrderTaylorMap's length should be preserved through a write and
    reload cycle.
    """
    original_line = _build_first_order_map_line(length = 0.35)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert reloaded_line["m1"].length == pytest.approx(0.35), (
        "Writer roundtrip should preserve FirstOrderTaylorMap length. "
        f"""Original: 0.35, reloaded: {reloaded_line["m1"].length}.""")


def test_first_order_taylor_map_writer_preserves_m0(tmp_path):
    """
    A FirstOrderTaylorMap's m0 (6-vector) should be preserved through a write
    and reload cycle.
    """
    m0 = np.array([1.0E-3, -2.0E-3, 3.0E-4, -4.0E-4, 5.0E-5, -6.0E-5])
    original_line = _build_first_order_map_line(m0 = m0)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert np.asarray(reloaded_line["m1"].m0).tolist() == pytest.approx(m0.tolist()), (
        "Writer roundtrip should preserve FirstOrderTaylorMap m0. "
        f"Original: {m0.tolist()}, reloaded: {np.asarray(reloaded_line['m1'].m0).tolist()}.")


def test_first_order_taylor_map_writer_preserves_m1(tmp_path):
    """
    A FirstOrderTaylorMap's m1 (6x6 matrix), including off-diagonal entries,
    should be preserved through a write and reload cycle.
    """
    m1 = np.eye(6)
    m1[0, 1] = 0.25
    m1[2, 3] = -0.5
    original_line = _build_first_order_map_line(m1 = m1)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    np.testing.assert_allclose(
        np.asarray(reloaded_line["m1"].m1), m1,
        err_msg = "Writer roundtrip should preserve FirstOrderTaylorMap m1, "
        "including off-diagonal entries.")


def test_first_order_taylor_map_writer_preserves_full_double_precision(tmp_path):
    """
    An m0 entry with many significant digits should survive a write and
    reload cycle at full double precision. The lattice file writes these
    coefficients to 24 decimal places, which exceeds the ~17 significant
    digits of IEEE 754 double precision.
    """
    precise = 0.12345678901234567E-3
    m0 = np.zeros(6)
    m0[0] = precise
    original_line = _build_first_order_map_line(m0 = m0)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert reloaded_line["m1"].m0[0] == pytest.approx(precise, rel = 1E-15), (
        "Writer roundtrip should preserve m0 at full double precision. "
        f"""Original: {precise!r}, reloaded: {reloaded_line["m1"].m0[0]!r}.""")


################################################################################
# SecondOrderTaylorMap
################################################################################
def test_second_order_taylor_map_writer_reloads_as_xsuite_second_order_taylor_map(tmp_path):
    """
    A written SecondOrderTaylorMap element should reload as an
    xt.SecondOrderTaylorMap in a clean Xsuite environment.
    """
    original_line = _build_second_order_map_line(R = np.eye(6) * 1.1)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert isinstance(reloaded_line["m1"], xt.SecondOrderTaylorMap), (
        "Written SecondOrderTaylorMap element `m1` should reload as "
        f"""xt.SecondOrderTaylorMap. Got: {type(reloaded_line["m1"]).__name__}.""")


def test_second_order_taylor_map_writer_preserves_element_name(tmp_path):
    """
    A written SecondOrderTaylorMap element should appear under its original
    name in the reloaded line.
    """
    original_line = _build_second_order_map_line(name = "fringe_out")
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert "fringe_out" in list(reloaded_line.element_names), (
        "Reloaded line should contain SecondOrderTaylorMap element "
        f"`fringe_out`. Got: {list(reloaded_line.element_names)}.")


def test_second_order_taylor_map_writer_preserves_length(tmp_path):
    """
    A SecondOrderTaylorMap's length should be preserved through a write and
    reload cycle.
    """
    original_line = _build_second_order_map_line(length = 0.6)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert reloaded_line["m1"].length == pytest.approx(0.6), (
        "Writer roundtrip should preserve SecondOrderTaylorMap length. "
        f"""Original: 0.6, reloaded: {reloaded_line["m1"].length}.""")


def test_second_order_taylor_map_writer_preserves_transverse_alignment(tmp_path):
    """Taylor-map transverse alignment must survive writer roundtrip."""
    original_line = _build_second_order_map_line(
        shift_x = 1.2e-3, shift_y = -0.8e-3, rot_s_rad = 0.2)
    reloaded = _writer_roundtrip(original_line, tmp_path)["m1"]
    assert reloaded.shift_x == pytest.approx(1.2e-3)
    assert reloaded.shift_y == pytest.approx(-0.8e-3)
    assert reloaded.rot_s_rad == pytest.approx(0.2)


def test_second_order_taylor_map_writer_preserves_k(tmp_path):
    """
    A SecondOrderTaylorMap's k (6-vector) should be preserved through a write
    and reload cycle.
    """
    k = np.array([1.0E-3, -2.0E-3, 3.0E-4, -4.0E-4, 5.0E-5, -6.0E-5])
    original_line = _build_second_order_map_line(k = k)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert np.asarray(reloaded_line["m1"].k).tolist() == pytest.approx(k.tolist()), (
        "Writer roundtrip should preserve SecondOrderTaylorMap k. "
        f"Original: {k.tolist()}, reloaded: {np.asarray(reloaded_line['m1'].k).tolist()}.")


def test_second_order_taylor_map_writer_preserves_r(tmp_path):
    """
    A SecondOrderTaylorMap's R (6x6 matrix), including off-diagonal entries,
    should be preserved through a write and reload cycle.
    """
    R = np.eye(6)
    R[0, 1] = 0.006
    R[2, 3] = -0.006
    original_line = _build_second_order_map_line(R = R)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    np.testing.assert_allclose(
        np.asarray(reloaded_line["m1"].R), R,
        err_msg = "Writer roundtrip should preserve SecondOrderTaylorMap R, "
        "including off-diagonal entries.")


def test_second_order_taylor_map_writer_preserves_t(tmp_path):
    """
    A SecondOrderTaylorMap's T (6x6x6 tensor), including a genuinely non-zero
    off-diagonal entry, should be preserved through a write and reload cycle
    -- the shape that exercises _format_taylor_map_array's 3D recursion.
    """
    T = np.zeros((6, 6, 6))
    T[0, 0, 5] = T[0, 5, 0] = -1.5E-5
    T[4, 1, 1] = 3.0E-3
    original_line = _build_second_order_map_line(T = T)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    np.testing.assert_allclose(
        np.asarray(reloaded_line["m1"].T), T,
        err_msg = "Writer roundtrip should preserve SecondOrderTaylorMap T, "
        "including off-diagonal entries.")


def test_second_order_taylor_map_writer_preserves_full_double_precision(tmp_path):
    """
    A k entry with many significant digits should survive a write and reload
    cycle at full double precision.
    """
    precise = 0.12345678901234567E-3
    k = np.zeros(6)
    k[0] = precise
    original_line = _build_second_order_map_line(k = k)
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert reloaded_line["m1"].k[0] == pytest.approx(precise, rel = 1E-15), (
        "Writer roundtrip should preserve k at full double precision. "
        f"""Original: {precise!r}, reloaded: {reloaded_line["m1"].k[0]!r}.""")


########################################
# SAD Soft Quadrupolar Fringes
########################################
def _build_soft_quadrupolar_fringe_line(a, b, field_rotation):
    """Build a minimal line containing one recognised SAD fringe map."""
    env = xt.Environment()
    env.new(name = "start", prototype = xt.Marker)
    env.new(name = "end", prototype = xt.Marker)
    create_sad_fringe_taylor_map(
        env,
        name                = "m1",
        soft_quadrupole     = {
            "a": a,
            "b": b},
        alignment           = {
            "shift_x":   1.2e-3,
            "shift_y":   -0.8e-3,
            "rot_s_rad": -field_rotation})
    line = env.new_line(name = "test", components = ["start", "m1", "end"])
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)
    return line


def test_sad_soft_quadrupolar_fringe_writer_is_compact_and_reproducible(tmp_path):
    """Emit one helper for recognised fringes and literals for generic maps."""
    line = _build_soft_quadrupolar_fringe_line(
        a = -3.125E-05,
        b = 0.006,
        field_rotation = 0.125)
    create_sad_fringe_taylor_map(
        line.env,
        name                = "m2",
        soft_quadrupole     = {
            "a": 2.5E-05,
            "b": -0.004},
        alignment           = {"rot_s_rad": 0.2})
    generic_k    = np.zeros(6)
    generic_k[0] = 0.25
    line.env.new(
        name      = "generic",
        prototype = xt.SecondOrderTaylorMap,
        k         = generic_k)
    line = line.env.new_line(
        name       = "mixed_test",
        components = ["start", "m1", "m2", "generic", "end"])
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    expected_k = np.asarray(line["m1"].k).copy()
    expected_R = np.asarray(line["m1"].R).copy()
    expected_T = np.asarray(line["m1"].T).copy()

    output_dir = tmp_path / "compact_fringe_writer"
    output_dir.mkdir()
    import sad2xs as s2x
    s2x.write_lattice(
        line = line, output_filename = "lattice",
        output_directory = str(output_dir), output_header = "test",
        offset_marker_locations = None,
        config = Config(_verbose = False))
    source = (output_dir / "lattice.py").read_text()

    assert source.count("def _create_sad_fringe_taylor_map(") == 1
    assert source.count("_create_sad_fringe_taylor_map(") == 3
    assert f'"rot_s_rad": {-0.125!r}' in source
    assert source.count("T           = [[[") == 1

    calls = [
        block.split(")")[0] for block in
        source.split("\n_create_sad_fringe_taylor_map(\n")[1:]]
    assert len(calls) == 2
    m1_call, m2_call = calls

    # Offsets are emitted only when non-zero; the helper defaults them
    assert "shift_x" in m1_call and "shift_y" in m1_call
    assert "shift_x" not in m2_call and "shift_y" not in m2_call

    # Emitted arguments use the writer's double-quoted, full-precision style
    assert '"m1"' in m1_call and "'" not in m1_call
    assert f'"a": {-3.125E-05!r}' in m1_call

    env = xt.Environment()
    env.call(str(output_dir / "lattice.py"))
    reloaded = env["m1"]
    parameters = env.metadata["sad2xs"]["fringe_taylor_maps"]["m1"]
    assert "soft_quadrupolar_fringes" not in env.metadata["sad2xs"]
    assert parameters["a"] == pytest.approx(-3.125E-05)
    assert parameters["b"] == pytest.approx(0.006)
    assert parameters["field_rotation"] == pytest.approx(0.125)
    assert not hasattr(reloaded, "_sad_k1_fringe_a")
    assert reloaded.shift_x == pytest.approx(1.2e-3)
    assert reloaded.shift_y == pytest.approx(-0.8e-3)
    np.testing.assert_array_equal(reloaded.k, expected_k)
    np.testing.assert_array_equal(reloaded.R, expected_R)
    np.testing.assert_array_equal(reloaded.T, expected_T)
    assert env["generic"].k[0] == pytest.approx(0.25)
    assert "generic" not in env.metadata[
        "sad2xs"]["fringe_taylor_maps"]


def test_hard_only_sad_fringe_helper_matches_converter(tmp_path):
    """The emitted helper must reproduce a signed hard-only fringe map."""
    env = xt.Environment()
    create_sad_fringe_taylor_map(
        env,
        name                = "fringe",
        hard_dipole         = {
            "k0": -0.001, "sk0": 0.0007, "length": -0.5},
        alignment           = {
            "shift_x": -0.6E-03,
            "shift_y": 0.9E-03,
            "rot_s_rad": -0.3},
        is_exit            = False)
    line = env.new_line(name = "test", components = ["fringe"])
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    original = line["fringe"]
    reloaded_line = _writer_roundtrip(line, tmp_path)
    reloaded      = reloaded_line["fringe"]

    for field in ("k", "R", "T"):
        np.testing.assert_allclose(
            getattr(reloaded, field), getattr(original, field),
            rtol = 1.0E-14, atol = 5.0E-17)
    for field in ("shift_x", "shift_y", "rot_s_rad"):
        assert getattr(reloaded, field) == pytest.approx(
            getattr(original, field))
    assert reloaded_line.env.metadata[
        "sad2xs"]["fringe_taylor_maps"]["fringe"] == env.metadata[
            "sad2xs"]["fringe_taylor_maps"]["fringe"]


def test_sad_soft_quadrupolar_fringe_writer_preserves_quad_dependency(tmp_path):
    """A reloaded QUAD fringe must still follow its body-strength variable."""
    env = xt.Environment()
    env["k1_q1"] = 0.3
    env.new(name = "start", prototype = xt.Marker)
    env.new(name = "end", prototype = xt.Marker)
    env.new(
        name = "q1", prototype = xt.Quadrupole,
        length = 1.0, k1 = "k1_q1")
    create_sad_fringe_taylor_map(
        env,
        name                = "m1",
        soft_quadrupole     = {
            "a": "-1.0e-4 * sqrt(k1_q1**2)",
            "b": "2.0e-2 * sqrt(k1_q1**2)"},
        alignment           = {
            "rot_s_rad": "-(0.5 * atan2(0.0, k1_q1))"})
    line = env.new_line(
        name = "test", components = ["start", "m1", "q1", "end"])
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)
    initial_R     = np.asarray(reloaded_line["m1"].R).copy()
    reloaded_line.env["k1_q1"] *= 2.0

    assert not np.array_equal(reloaded_line["m1"].R, initial_R), (
        "Writing and reloading should preserve the fringe's dependency on "
        "the existing QUAD strength variable.")


def test_complete_mult_fringe_writer_preserves_maps_order_and_tracking(tmp_path):
    """The five-element MULT model must be self-contained after reloading."""
    env       = xt.Environment()
    alignment = {"shift_x": 1.2e-3, "shift_y": -0.8e-3, "rot_s_rad": 0.2}
    env.elements["m1_hard_edge_in"] = xt.MultipoleEdge(
        kn = [0.0, 0.2], ks = [0.0, -0.06], order = 1,
        is_exit = False, **alignment)
    env.elements["m1_hard_edge_out"] = xt.MultipoleEdge(
        kn = [0.0, 0.2], ks = [0.0, -0.06], order = 1,
        is_exit = True, **alignment)
    env.metadata.setdefault("sad2xs", {})[
        "mult_hard_quadrupolar_edges"] = {
            "m1_hard_edge_in": {}, "m1_hard_edge_out": {}}
    for side, is_exit in (("in", False), ("out", True)):
        create_sad_fringe_taylor_map(
            env,
            name                = f"m1_fringe_{side}",
            soft_quadrupole     = {
                "a": -3.125e-5 if not is_exit else 3.125e-5,
                "b": 0.006,
                "relative_rotation": -0.075},
            hard_dipole         = {
                "k0": 0.001, "sk0": -0.0007, "length": 0.5},
            alignment           = alignment,
            is_exit            = is_exit)
    env.elements["m1"] = xt.Multipole(
        length = 0.5, knl = [0.001, 0.1], ksl = [-0.0007, 0.03],
        _isthick = True, **alignment)
    face_model = [
        "m1_hard_edge_in", "m1_fringe_in", "m1",
        "m1_fringe_out", "m1_hard_edge_out"]
    components = face_model + face_model
    line = env.new_line(name = "test", components = components)
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)
    table = line.get_table()
    mults = table.rows[table.element_type == "Multipole"]
    config = Config()
    line.set(
        mults,
        model               = config.MODEL_MULT,
        integrator          = config.INTEGRATOR_MULT,
        num_multipole_kicks = config.N_INTEGRATOR_KICKS_MULT)

    original_coefficients = {
        name: (np.asarray(line[name].k).copy(),
               np.asarray(line[name].R).copy(),
               np.asarray(line[name].T).copy())
        for name in ("m1_fringe_in", "m1_fringe_out")}
    initial = xt.Particles(
        "electron", p0c = 1.0E9,
        x = [1e-3, -2e-3, 0.4e-3],
        px = [2e-4, -1e-4, 0.3e-4],
        y = [-0.5e-3, 0.7e-3, 0.9e-3],
        py = [0.3e-4, -0.2e-4, 0.6e-4],
        zeta = [0.0, 1e-3, -2e-3], delta = [0.0, 0.01, -0.01])
    expected = initial.copy()
    line.track(expected)

    reloaded = _writer_roundtrip(line, tmp_path)

    repeated_components = [
        f"{name}.{repeat}"
        for repeat in (0, 1)
        for name in face_model]
    assert list(reloaded.element_names) == repeated_components
    sad2xs_metadata = reloaded.env.metadata["sad2xs"]
    for repeat in (0, 1):
        assert f"m1_fringe_in.{repeat}" \
            in sad2xs_metadata["fringe_taylor_maps"]
        assert f"m1_hard_edge_in.{repeat}" \
            in sad2xs_metadata["mult_hard_quadrupolar_edges"]
    for repeat in (0, 1):
        assert reloaded[f"m1_hard_edge_in.{repeat}"].is_exit == 0
        assert reloaded[f"m1_hard_edge_out.{repeat}"].is_exit == 1
    for name, coefficients in original_coefficients.items():
        for repeat in (0, 1):
            repeated_name = f"{name}.{repeat}"
            for actual, expected_coefficient in zip(
                    (reloaded[repeated_name].k,
                     reloaded[repeated_name].R,
                     reloaded[repeated_name].T),
                    coefficients):
                np.testing.assert_allclose(
                    actual, expected_coefficient, rtol = 1e-14, atol = 5e-17)

    actual = initial.copy()
    reloaded.track(actual)
    for coordinate in ("x", "px", "y", "py", "zeta", "delta"):
        np.testing.assert_allclose(
            getattr(actual, coordinate), getattr(expected, coordinate),
            rtol = 0.0, atol = 1e-15)

    source = (tmp_path / "writer_output" / "test_lattice.py").read_text()
    assert source.count("def _create_sad_fringe_taylor_map(") == 1

    reverse_line_element_order(reloaded)
    assert list(reloaded.element_names) == [
        "-m1_hard_edge_out.1", "-m1_fringe_out.1", "m1.1",
        "-m1_fringe_in.1", "-m1_hard_edge_in.1",
        "-m1_hard_edge_out.0", "-m1_fringe_out.0", "m1.0",
        "-m1_fringe_in.0", "-m1_hard_edge_in.0"]
    for repeat in (0, 1):
        assert reloaded[f"-m1_hard_edge_out.{repeat}"].is_exit == 0
        assert reloaded[f"-m1_hard_edge_in.{repeat}"].is_exit == 1


def test_reversal_only_soft_quadrupolar_fringe_writes_under_root_name(tmp_path):
    """A line containing only ``-name`` must retain that reversed face map."""
    line = _build_soft_quadrupolar_fringe_line(
        a = -3.125E-05,
        b = 0.006,
        field_rotation = 0.125)
    reversed_name = create_reversed_component("-m1", line.env)
    line = line.env.new_line(
        name = "reversed_test", components = ["start", reversed_name, "end"])
    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)
    expected_R = np.asarray(line[reversed_name].R).copy()

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)

    assert "m1" in reloaded_line.element_names
    parameters = reloaded_line.env.metadata[
        "sad2xs"]["fringe_taylor_maps"]["m1"]
    assert parameters["a"] == pytest.approx(+3.125E-05)
    np.testing.assert_allclose(reloaded_line["m1"].R, expected_R)


################################################################################
# Minus-Sign Root-Name Cleanup
################################################################################
def test_first_order_taylor_map_writer_strips_minus_sign_without_matching_root(tmp_path):
    """
    A FirstOrderTaylorMap named with a leading "-" and no non-minus sibling in
    the line should reload under the stripped (non-minus) name, matching
    Cavity's convention -- a direction-symmetric element gains nothing from
    keeping a reversal-only name.
    """
    original_line = _build_first_order_map_line(name = "-fringe_in")
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert "fringe_in" in list(reloaded_line.element_names), (
        "A FirstOrderTaylorMap named '-fringe_in' with no 'fringe_in' sibling "
        "should reload under the stripped name 'fringe_in'. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert "-fringe_in" not in list(reloaded_line.element_names), (
        "The minus-prefixed name should not survive when no non-minus "
        f"sibling exists. Got: {list(reloaded_line.element_names)}.")


def test_first_order_taylor_map_writer_keeps_minus_sign_with_matching_root(tmp_path):
    """
    When both "name" and "-name" FirstOrderTaylorMap elements exist in the
    same line, both are genuinely distinct maps and neither should be
    collapsed away.
    """
    m0_plus  = np.array([1.0, 0, 0, 0, 0, 0])
    m0_minus = np.array([-1.0, 0, 0, 0, 0, 0])

    line = xt.Line(
        elements = [
            xt.Marker(),
            xt.FirstOrderTaylorMap(m0 = m0_plus),
            xt.FirstOrderTaylorMap(m0 = m0_minus),
            xt.Marker(),
        ],
        element_names = ["start", "fringe_in", "-fringe_in", "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)

    assert "fringe_in" in list(reloaded_line.element_names), (
        "Both 'fringe_in' and '-fringe_in' should survive when both exist. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert "-fringe_in" in list(reloaded_line.element_names), (
        "Both 'fringe_in' and '-fringe_in' should survive when both exist. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert reloaded_line["fringe_in"].m0[0] == pytest.approx(1.0), (
        "The non-minus element's own m0 should be preserved independently.")
    assert reloaded_line["-fringe_in"].m0[0] == pytest.approx(-1.0), (
        "The minus-prefixed element's own m0 should be preserved independently.")


def test_second_order_taylor_map_writer_strips_minus_sign_without_matching_root(tmp_path):
    """
    A SecondOrderTaylorMap named with a leading "-" and no non-minus sibling
    in the line should reload under the stripped (non-minus) name, matching
    Cavity's convention -- a direction-symmetric element gains nothing from
    keeping a reversal-only name.
    """
    original_line = _build_second_order_map_line(name = "-fringe_in")
    reloaded_line = _writer_roundtrip(line = original_line, tmp_path = tmp_path)

    assert "fringe_in" in list(reloaded_line.element_names), (
        "A SecondOrderTaylorMap named '-fringe_in' with no 'fringe_in' "
        "sibling should reload under the stripped name 'fringe_in'. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert "-fringe_in" not in list(reloaded_line.element_names), (
        "The minus-prefixed name should not survive when no non-minus "
        f"sibling exists. Got: {list(reloaded_line.element_names)}.")


def test_second_order_taylor_map_writer_keeps_minus_sign_with_matching_root(tmp_path):
    """
    When both "name" and "-name" SecondOrderTaylorMap elements exist in the
    same line, both are genuinely distinct maps and neither should be
    collapsed away.
    """
    line = xt.Line(
        elements = [
            xt.Marker(),
            xt.SecondOrderTaylorMap(k = np.array([1.0, 0, 0, 0, 0, 0])),
            xt.SecondOrderTaylorMap(k = np.array([-1.0, 0, 0, 0, 0, 0])),
            xt.Marker(),
        ],
        element_names = ["start", "fringe_in", "-fringe_in", "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)

    assert "fringe_in" in list(reloaded_line.element_names), (
        "Both 'fringe_in' and '-fringe_in' should survive when both exist. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert "-fringe_in" in list(reloaded_line.element_names), (
        "Both 'fringe_in' and '-fringe_in' should survive when both exist. "
        f"Got: {list(reloaded_line.element_names)}.")
    assert reloaded_line["fringe_in"].k[0] == pytest.approx(1.0), (
        "The non-minus element's own k should be preserved independently.")
    assert reloaded_line["-fringe_in"].k[0] == pytest.approx(-1.0), (
        "The minus-prefixed element's own k should be preserved independently.")


################################################################################
# Multi-Element Behaviour
################################################################################
def test_taylor_maps_writer_preserves_multiple_maps_independently(tmp_path):
    """
    Multiple FirstOrderTaylorMap and SecondOrderTaylorMap elements in one
    line should each preserve their own coefficients independently through a
    single write and reload cycle.
    """
    m1 = np.eye(6)
    m1[0, 1] = 0.1
    k = np.zeros(6)
    k[0] = 0.2

    line = xt.Line(
        elements = [
            xt.Marker(),
            xt.FirstOrderTaylorMap(m1 = m1),
            xt.SecondOrderTaylorMap(k = k),
            xt.Marker(),
        ],
        element_names = ["start", "first", "second", "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)

    np.testing.assert_allclose(
        np.asarray(reloaded_line["first"].m1), m1,
        err_msg = "The FirstOrderTaylorMap's m1 should be preserved "
        "independently of the SecondOrderTaylorMap in the same line.")
    assert reloaded_line["second"].k[0] == pytest.approx(0.2), (
        "The SecondOrderTaylorMap's k should be preserved independently of "
        "the FirstOrderTaylorMap in the same line.")


def test_taylor_maps_writer_preserves_element_order(tmp_path):
    """
    Taylor map elements interleaved with markers should appear in the same
    order after a write and reload cycle.
    """
    line = xt.Line(
        elements = [
            xt.Marker(),
            xt.SecondOrderTaylorMap(k = np.array([0.1, 0, 0, 0, 0, 0])),
            xt.Marker(),
            xt.SecondOrderTaylorMap(k = np.array([0.2, 0, 0, 0, 0, 0])),
            xt.Marker(),
        ],
        element_names = ["start", "fringe_in", "mid", "fringe_out", "end"])

    line.particle_ref = xt.Particles("electron", p0c = 1.0E9)

    reloaded_line = _writer_roundtrip(line = line, tmp_path = tmp_path)

    assert list(reloaded_line.element_names) == list(line.element_names), (
        "Writer roundtrip should preserve Taylor map element names and order. "
        f"Original: {list(line.element_names)}; "
        f"Reloaded: {list(reloaded_line.element_names)}.")
