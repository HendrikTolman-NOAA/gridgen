# WAVEWATCH III (WW3) / WAVEWATCH IV (WW4) Gridgen Package
#
# Copyright 2026 National Weather Service (NWS), NOAA. All rights reserved.
# NWS often uses Generative AI (GenAI) for code development and refactoring.
# Whenever GenAI is used, NWS requires a full human review of code before it
# is added to its repositories.
#
# @author Aldgisl (Agentic AI), Hendrik Tolman
# @author Jules (Agentic AI) (contributor)
# @date Initial: 2026-10-06
# @date Latest Update: 2026-12-04

"""Unit tests for user-defined optional coastal polygon loading."""

from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import scipy.io as sio

from gridgen.coordinates import create_regular_grid
from gridgen.masking import clean_mask, load_user_polygons


class DummyBound:
    """Dummy struct class for MAT user_bound objects."""

    def __init__(self, x: np.ndarray, y: np.ndarray, level: int = 1) -> None:
        self.x = x
        self.y = y
        self.level = level


def test_load_user_polygons_txt(tmp_path) -> None:
    """Test loading optional user coastal polygons from plain text format with flag file switches."""
    ref_dir = str(tmp_path)
    txt_filename = "optional_coastal_polygons.txt"
    txt_path = os.path.join(ref_dir, txt_filename)

    # Write dummy plain text polygons file
    with open(txt_path, "w") as f:
        f.write("# Polygon 1: Test Poly 1 (Level: 1, Points: 5)\n")
        f.write("10.0 10.0\n20.0 10.0\n20.0 20.0\n10.0 20.0\n10.0 10.0\n\n")
        f.write("# Polygon 2: Test Poly 2 (Level: 1, Points: 5)\n")
        f.write("30.0 30.0\n40.0 30.0\n40.0 40.0\n30.0 40.0\n30.0 30.0\n\n")

    # Create flag file enabling only polygon 2 (0 then 1)
    flag_path = os.path.join(ref_dir, "user_polygons.flag")
    with open(flag_path, "w") as f:
        f.write("1 0\n")
        f.write("2 1\n")

    active_polys = load_user_polygons(
        ref_dir=ref_dir, flag_file=flag_path
    )

    assert len(active_polys) == 1
    assert np.isclose(active_polys[0]["west"], 30.0)
    assert np.isclose(active_polys[0]["east"], 40.0)


def test_load_repo_gridgen_data() -> None:
    """Test loading actual repository gridgen_data files with default parameters."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert isinstance(active_polys, list)
    # user_polygons.flag has 142 active polygons set to 1 out of 164 total (Orkney, Inner Hebrides enabled; Shetland, Faroe, Hebrides disabled; Samborombón Bay disabled; Bahia Lomas disabled; Brazil, Argentina, and Chili coastal bays added; Greenland fjords enabled)
    assert len(active_polys) == 142

    txt_file = os.path.join(gridgen_data_dir, "optional_coastal_polygons.txt")
    assert os.path.exists(txt_file)
    mat_file = os.path.join(gridgen_data_dir, "optional_coastal_polygons.mat")
    assert not os.path.exists(mat_file)


def test_strict_polygon_filename_requirement(tmp_path) -> None:
    """Test that load_user_polygons strictly requires optional_coastal_polygons.txt and disallows alternate file names/formats."""
    ref_dir = str(tmp_path)
    mat_filename = "optional_coastal_polygons.mat"
    mat_path = os.path.join(ref_dir, mat_filename)

    poly1 = DummyBound(
        np.array([10.0, 20.0, 20.0, 10.0, 10.0]),
        np.array([10.0, 10.0, 20.0, 20.0, 10.0]),
    )
    sio.savemat(mat_path, {"user_bound": np.array([poly1], dtype=object)})

    flag_path = os.path.join(ref_dir, "user_polygons.flag")
    with open(flag_path, "w") as f:
        f.write("1 1\n")

    # .mat file should not be loaded
    active_polys = load_user_polygons(ref_dir=ref_dir, flag_file=flag_path)
    # Ensure none of the loaded polygons come from the .mat file (which had west == 10.0)
    for p in active_polys:
        assert not np.isclose(p["west"], 10.0)


def test_custom_user_polygons_flag(tmp_path) -> None:
    """Test loading user polygons with a custom user-defined flag file name."""
    ref_dir = str(tmp_path)
    txt_path = os.path.join(ref_dir, "optional_coastal_polygons.txt")
    with open(txt_path, "w") as f:
        f.write("# Polygon 1: Test Poly 1 (Level: 1, Points: 5)\n")
        f.write("0.0 0.0\n10.0 0.0\n10.0 10.0\n0.0 10.0\n0.0 0.0\n\n")
        f.write("# Polygon 2: Test Poly 2 (Level: 1, Points: 5)\n")
        f.write("20.0 20.0\n30.0 20.0\n30.0 30.0\n20.0 30.0\n20.0 20.0\n\n")

    custom_flag_path = os.path.join(ref_dir, "my_custom.flag")
    with open(custom_flag_path, "w") as f:
        f.write("1 0\n2 1\n")

    active_polys = load_user_polygons(ref_dir=ref_dir, flag_file="my_custom.flag")
    assert len(active_polys) == 1
    assert np.isclose(active_polys[0]["west"], 20.0)


def test_obstruction_progress_counter(capsys) -> None:
    """Test that create_obstr writes a progress counter to stdout."""
    from gridgen.obstructions import create_obstr

    x, y = create_regular_grid(
        NX=5, NY=5, LON_START=0.0, LON_END=4.0, LAT_START=0.0, LAT_END=4.0
    )
    mask = np.ones_like(x, dtype=int)
    poly = {
        "x": np.array([1.0, 3.0, 3.0, 1.0, 1.0]),
        "y": np.array([1.0, 1.0, 3.0, 3.0, 1.0]),
        "level": 1,
    }

    _ObsX, _ObsY = create_obstr(x, y, [poly], mask)
    captured = capsys.readouterr()
    assert "Calculating subgrid obstructions..." in captured.out


def test_clean_mask_global_closure() -> None:
    """Test polygon masking properly addresses 360-degree longitude wrap-around on global grid."""
    lon, lat = create_regular_grid(
        NX=36,
        NY=18,
        LON_START=0.0,
        LON_END=350.0,
        LAT_START=-80.0,
        LAT_END=80.0,
    )
    mask = np.ones_like(lon, dtype=int)

    # Polygon at negative longitudes [-10, 10]
    poly_neg = {
        "x": np.array([-10.0, 10.0, 10.0, -10.0, -10.0]),
        "y": np.array([-10.0, -10.0, 10.0, 10.0, -10.0]),
        "level": 1,
    }

    # Apply clean_mask on global grid (longitudes 0..350)
    cleaned = clean_mask(lon, lat, mask, [poly_neg])

    # Check that cells in [0, 10] AND cells in [350, 360] (350 = -10 mod 360) are masked dry (0)
    idx_start = np.where((lon >= 0.0) & (lon <= 10.0) & (lat >= -10.0) & (lat <= 10.0))
    idx_end = np.where((lon >= 350.0) & (lat >= -10.0) & (lat <= 10.0))

    assert np.all(cleaned[idx_start] == 0)
    assert np.all(cleaned[idx_end] == 0)


def test_cli_automatic_user_polygons_and_local_flags(tmp_path) -> None:
    """Test gridgen CLI automatic polygon loading by default, --local-polygons, and --no-user-polygons."""
    # Setup dummy reference bathymetry dataset
    ref_dir = tmp_path / "ref_data"
    ref_dir.mkdir(parents=True, exist_ok=True)

    import xarray as xr

    lon = np.linspace(0.0, 360.0, 10)
    lat = np.linspace(-90.0, 90.0, 10)
    z = np.full((10, 10), -50.0)
    ds = xr.Dataset(
        data_vars={"z": (("y", "x"), z)},
        coords={"x": lon, "y": lat},
    )
    ds.to_netcdf(ref_dir / "etopo2.nc")

    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Default CLI run (automatically loads polygons from gridgen_data)
    cmd1 = [
        sys.executable,
        "-m",
        "gridgen.cli",
        "--name",
        "test_default",
        "--ref-dir",
        str(ref_dir),
        "--out-dir",
        str(out_dir),
        "--nx",
        "10",
        "--ny",
        "10",
    ]
    res1 = subprocess.run(cmd1, capture_output=True, text=True, check=False)
    assert res1.returncode == 0
    assert "Loaded 142 active user-defined coastal polygons." in res1.stdout

    # 2. Local polygons run
    local_poly_dir = tmp_path / "local_run"
    local_poly_dir.mkdir(parents=True, exist_ok=True)
    with open(local_poly_dir / "optional_coastal_polygons.txt", "w") as f:
        f.write("# Polygon 1: Local Poly (Level: 1, Points: 5)\n")
        f.write("0.0 0.0\n10.0 0.0\n10.0 10.0\n0.0 10.0\n0.0 0.0\n\n")
    with open(local_poly_dir / "user_polygons.flag", "w") as f:
        f.write("1 1\n")

    cmd2 = [
        sys.executable,
        "-m",
        "gridgen.cli",
        "--name",
        "test_local",
        "--ref-dir",
        str(ref_dir),
        "--out-dir",
        str(out_dir),
        "--nx",
        "10",
        "--ny",
        "10",
        "--local-polygons",
    ]
    res2 = subprocess.run(cmd2, cwd=str(local_poly_dir), capture_output=True, text=True, check=False)
    assert res2.returncode == 0
    assert "Loaded 1 active user-defined coastal polygons." in res2.stdout

    # 3. No user polygons run
    cmd3 = [
        sys.executable,
        "-m",
        "gridgen.cli",
        "--name",
        "test_no_poly",
        "--ref-dir",
        str(ref_dir),
        "--out-dir",
        str(out_dir),
        "--nx",
        "10",
        "--ny",
        "10",
        "--no-user-polygons",
    ]
    res3 = subprocess.run(cmd3, capture_output=True, text=True, check=False)
    assert res3.returncode == 0
    assert "active user-defined coastal polygons" not in res3.stdout

    # 4. All polygons run
    cmd4 = [
        sys.executable,
        "-m",
        "gridgen.cli",
        "--name",
        "test_all_poly",
        "--ref-dir",
        str(ref_dir),
        "--out-dir",
        str(out_dir),
        "--nx",
        "10",
        "--ny",
        "10",
        "--all-polygons",
    ]
    res4 = subprocess.run(cmd4, capture_output=True, text=True, check=False)
    assert res4.returncode == 0
    assert "Loaded 164 active user-defined coastal polygons." in res4.stdout


def test_caspian_sea_polygon_loading_and_masking() -> None:
    """Test that the Caspian Sea user polygon (Polygon 1) loads and successfully masks Caspian Sea points."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    # Load all polygons using all_polygons=True
    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    # Caspian Sea is now Polygon 1
    caspian_poly = None
    for p in all_polys:
        if p["west"] < 48.0 and p["east"] > 54.0 and p["south"] < 37.0 and p["north"] > 46.0:
            caspian_poly = p
            break

    assert caspian_poly is not None, "Caspian Sea polygon must be present in loaded polygons"

    # Create a grid covering the Caspian Sea (48°E - 54°E, 38°N - 46°N)
    lon, lat = create_regular_grid(
        NX=10,
        NY=10,
        LON_START=48.0,
        LON_END=54.0,
        LAT_START=38.0,
        LAT_END=46.0,
    )
    mask = np.ones_like(lon, dtype=int)

    cleaned_mask = clean_mask(lon, lat, mask, [caspian_poly])

    # Center cell (51°E, 42°N) is well inside the Caspian Sea and should be masked dry (0)
    assert cleaned_mask[5, 5] == 0


def test_netherlands_polygons_loading_and_masking() -> None:
    """Test that Netherlands below sea level polygon 2 (covering IJsselmeer, Markermeer, Noord/Zuid Holland, Utrecht) and Wester Schelde (Polygon 15) load separately and mask points correctly."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    nl_poly = next(p for p in all_polys if "Netherlands below sea level" in p.get("name", ""))
    ws_poly = next(p for p in all_polys if "Wester Schelde" in p.get("name", ""))

    assert nl_poly is not None, "Netherlands below sea level polygon 2 must be present"
    assert ws_poly is not None, "Netherlands below sea level Wester Schelde polygon 15 must be present"

    # Test IJsselmeer point (5.2°E, 52.6°N) -> inside Netherlands polygon 2, outside Wester Schelde polygon 14
    lon_ij, lat_ij = create_regular_grid(
        NX=5, NY=5, LON_START=5.0, LON_END=5.4, LAT_START=52.4, LAT_END=52.8
    )
    mask_ij = np.ones_like(lon_ij, dtype=int)
    cleaned_ij = clean_mask(lon_ij, lat_ij, mask_ij, [nl_poly])
    assert cleaned_ij[2, 2] == 0
    cleaned_ij_ws = clean_mask(lon_ij, lat_ij, mask_ij, [ws_poly])
    assert cleaned_ij_ws[2, 2] == 1

    # Test Amsterdam (Noord Holland) point (4.9°E, 52.37°N) -> inside Netherlands polygon 2
    lon_ams, lat_ams = create_regular_grid(
        NX=3, NY=3, LON_START=4.8, LON_END=5.0, LAT_START=52.3, LAT_END=52.4
    )
    mask_ams = np.ones_like(lon_ams, dtype=int)
    cleaned_ams = clean_mask(lon_ams, lat_ams, mask_ams, [nl_poly])
    assert cleaned_ams[1, 1] == 0

    # Test Rotterdam (Zuid Holland) point (4.48°E, 51.92°N) -> inside Netherlands polygon 2
    lon_rot, lat_rot = create_regular_grid(
        NX=3, NY=3, LON_START=4.4, LON_END=4.6, LAT_START=51.85, LAT_END=51.95
    )
    mask_rot = np.ones_like(lon_rot, dtype=int)
    cleaned_rot = clean_mask(lon_rot, lat_rot, mask_rot, [nl_poly])
    assert cleaned_rot[1, 1] == 0

    # Test Utrecht city point (5.12°E, 52.09°N) -> inside Netherlands polygon 2
    lon_utr, lat_utr = create_regular_grid(
        NX=3, NY=3, LON_START=5.0, LON_END=5.2, LAT_START=52.0, LAT_END=52.2
    )
    mask_utr = np.ones_like(lon_utr, dtype=int)
    cleaned_utr = clean_mask(lon_utr, lat_utr, mask_utr, [nl_poly])
    assert cleaned_utr[1, 1] == 0

    # Test Wester Schelde point (3.8°E, 51.35°N) -> inside Wester Schelde polygon 14, outside Netherlands polygon 2
    lon_ws, lat_ws = create_regular_grid(
        NX=3, NY=3, LON_START=3.7, LON_END=3.9, LAT_START=51.3, LAT_END=51.4
    )
    mask_ws = np.ones_like(lon_ws, dtype=int)
    cleaned_ws = clean_mask(lon_ws, lat_ws, mask_ws, [ws_poly])
    assert cleaned_ws[1, 1] == 0
    cleaned_ws_ij = clean_mask(lon_ws, lat_ws, mask_ws, [nl_poly])
    assert cleaned_ws_ij[1, 1] == 1


def test_oresund_polygon_loading_and_masking() -> None:
    """Test that Denmark - Oresund polygon 14 loads correctly and masks points in the Oresund sound."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    oresund_poly = next(p for p in all_polys if "Oresund" in p.get("name", ""))
    assert oresund_poly is not None, "Oresund polygon must be present"

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142
    assert any("Oresund" in p.get("name", "") for p in active_polys)

    # Test Oresund point (12.6°E, 55.68°N) near Copenhagen
    lon_or, lat_or = create_regular_grid(
        NX=3, NY=3, LON_START=12.5, LON_END=12.7, LAT_START=55.6, LAT_END=55.76
    )
    mask_or = np.ones_like(lon_or, dtype=int)
    cleaned_or = clean_mask(lon_or, lat_or, mask_or, [oresund_poly])
    assert cleaned_or[1, 1] == 0


def test_waddenzee_polygons_loading_and_masking() -> None:
    """Test that Waddenzee polygons (16 and 17) load correctly and mask expected regions."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    poly_east = next(p for p in all_polys if "Waddenzee East" in p.get("name", ""))
    poly_north = next(p for p in all_polys if "Waddenzee North" in p.get("name", ""))

    assert poly_east is not None, "Waddenzee East polygon 15 must be present"
    assert poly_north is not None, "Waddenzee North polygon 16 must be present"

    # Test Waddenzee East point (7.0°E, 53.6°N)
    lon_e, lat_e = create_regular_grid(
        NX=3, NY=3, LON_START=6.9, LON_END=7.1, LAT_START=53.5, LAT_END=53.7
    )
    mask_e = np.ones_like(lon_e, dtype=int)
    cleaned_e = clean_mask(lon_e, lat_e, mask_e, [poly_east])
    assert cleaned_e[1, 1] == 0

    # Test Waddenzee North point (8.6°E, 54.5°N)
    lon_n, lat_n = create_regular_grid(
        NX=3, NY=3, LON_START=8.5, LON_END=8.7, LAT_START=54.4, LAT_END=54.6
    )
    mask_n = np.ones_like(lon_n, dtype=int)
    cleaned_n = clean_mask(lon_n, lat_n, mask_n, [poly_north])
    assert cleaned_n[1, 1] == 0


def test_japan_polygons_loading_and_masking() -> None:
    """Test that Japan coastal polygons (Uchiura Bay, Mutsu Bay, Tokyo Bay, Ise Bay, Osaka Bay, Seto Inland Sea, Yamaguchi Bay, Ariake Sea, Kagoshima Bay, Omura Bay) load and mask points correctly."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142

    japan_names = [
        "Japan - Uchiura Bay",
        "Japan - Mutsu Bay",
        "Japan - Tokyo Bay",
        "Japan - Ise Bay",
        "Japan - Osaka Bay",
        "Japan - Seto Inland Sea",
        "Japan - Yamaguchi Bay",
        "Japan - Ariake Sea",
        "Japan - Kagoshima Bay",
        "Japan - Omura Bay",
    ]

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    japan_polys = [p for p in all_polys if any(name in p.get("name", "") for name in japan_names)]
    assert len(japan_polys) == 10

    # Tokyo Bay test point (139.8°E, 35.5°N)
    tokyo_poly = next(p for p in japan_polys if "Tokyo Bay" in p.get("name", ""))
    lon_tb, lat_tb = create_regular_grid(
        NX=3, NY=3, LON_START=139.7, LON_END=139.9, LAT_START=35.4, LAT_END=35.6
    )
    mask_tb = np.ones_like(lon_tb, dtype=int)
    cleaned_tb = clean_mask(lon_tb, lat_tb, mask_tb, [tokyo_poly])
    assert cleaned_tb[1, 1] == 0


def test_norway_and_uk_polygons_loading_and_masking() -> None:
    """Test loading, active switches, and masking for Norway, UK coastal polygons, and island group polygons."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    norway_names = [
        "Norway - Oslofjord",
        "Norway - Hardangerfjord",
        "Norway - Sognefjord",
        "Norway - Trondheimsfjord",
        "Norway - Vestfjorden",
        "Norway - Varangerfjorden",
        "Norway - Northern Fjords",
    ]

    uk_names = [
        "UK - Firth of Forth",
        "UK - Moray Firth",
        "UK - Solway Firth",
        "UK - The Wash",
        "UK - Thames Estuary",
        "UK - Bristol Channel",
        "UK - Irish Sea",
        "UK - Orkney Islands",
        "UK - Shetland Islands",
        "UK - Hebrides",
        "UK - Inner Hebrides",
    ]

    island_names = [
        "UK - Orkney Islands",
        "UK - Shetland Islands",
        "UK - Hebrides",
        "Faroe Islands",
    ]

    norway_polys = [p for p in all_polys if any(name in p.get("name", "") for name in norway_names)]
    uk_polys = [p for p in all_polys if any(name in p.get("name", "") for name in uk_names)]
    island_polys = [p for p in all_polys if any(name in p.get("name", "") for name in island_names)]

    assert len(norway_polys) == 7
    assert len(uk_polys) == 11
    assert len(island_polys) == 4

    # Verify Orkney, Shetland, Hebrides, Faroe point counts >= 18 points (doubled point count)
    for island in island_polys:
        assert len(island["x"]) >= 18, f"Island polygon '{island['name']}' must have >= 18 points"

    # Verify Inner Hebrides & Firth of Clyde polygon has >= 25 points
    clyde_poly = next(p for p in uk_polys if "Inner Hebrides" in p.get("name", ""))
    assert clyde_poly is not None
    assert len(clyde_poly["x"]) >= 25, "Inner Hebrides / Firth of Clyde polygon must have >= 25 points"

    # Verify Kurisches Haff polygon
    kurisches_poly = next(p for p in all_polys if "Kurisches Haff" in p.get("name", ""))
    assert kurisches_poly is not None

    # Verify Greifswald and Rugen polygon
    greifswald_poly = next(p for p in all_polys if "Greifswald" in p.get("name", ""))
    assert greifswald_poly is not None

    # Verify Aland / Turku polygon has tightened points (~25 points)
    aland_poly = next(p for p in all_polys if "Aland" in p.get("name", ""))
    assert len(aland_poly["x"]) >= 24, "Aland / Turku polygon must have >= 24 points"

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142

    active_norway = [p for p in active_polys if any(name in p.get("name", "") for name in norway_names)]
    active_uk = [p for p in active_polys if any(name in p.get("name", "") for name in uk_names)]

    assert len(active_norway) == 6
    # Irish Sea, Shetland, outer Hebrides disabled; Orkney and Inner Hebrides enabled in UK set (8 active out of 11)
    assert len(active_uk) == 8

    # Ensure Orkney and Inner Hebrides are active, while Shetland, Faroe, and outer Hebrides are disabled
    assert any("Orkney" in p.get("name", "") for p in active_polys)
    assert any("Inner Hebrides" in p.get("name", "") for p in active_polys)
    assert not any("Shetland" in p.get("name", "") for p in active_polys)
    assert not any("Faroe" in p.get("name", "") for p in active_polys)
    assert not any(p.get("name", "") == "UK - Hebrides" for p in active_polys)

    irish_sea = next(p for p in uk_polys if "Irish Sea" in p.get("name", ""))
    assert irish_sea["name"] != ""
    assert not any("Irish Sea" in p.get("name", "") for p in active_polys)

    # Test masking for Norway - Oslofjord (10.6°E, 59.5°N)
    oslo_poly = next(p for p in norway_polys if "Oslofjord" in p.get("name", ""))
    lon_os, lat_os = create_regular_grid(
        NX=3, NY=3, LON_START=10.5, LON_END=10.7, LAT_START=59.4, LAT_END=59.6
    )
    mask_os = np.ones_like(lon_os, dtype=int)
    cleaned_os = clean_mask(lon_os, lat_os, mask_os, [oslo_poly])
    assert cleaned_os[1, 1] == 0


def test_iceland_polygons_loading_and_masking() -> None:
    """Test loading, switch flags, and masking behavior for Iceland bays and fjords."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)

    iceland_all = [p for p in all_polys if "Iceland -" in p.get("name", "")]
    assert len(iceland_all) == 11

    iceland_expected = [
        ("Iceland - Eyjafjörður", True, (-18.25, 65.95)),
        ("Iceland - Skagafjörður", True, (-19.6, 65.85)),
        ("Iceland - Húnaflói", True, (-21.14, 65.32)),
        ("Iceland - Ísafjarðardjúp", True, (-22.8, 66.0)),
        ("Iceland - Breiðafjörður", True, (-22.54, 65.36)),
        ("Iceland - Faxaflói", False, (-22.3, 64.3)),
        ("Iceland - Þistilfjörður", True, (-15.5, 66.3)),
        ("Iceland - Bakkaflói", True, (-14.9, 66.1)),
        ("Iceland - Skjálfandi", True, (-17.4, 66.05)),
        ("Iceland - Öxnafjörður", True, (-16.8, 66.25)),
        ("Iceland - Vopnafjörður", True, (-14.75, 65.77)),
    ]

    for name, should_be_active, (lon_pt, lat_pt) in iceland_expected:
        poly_entry = next(p for p in iceland_all if name in p.get("name", ""))
        assert poly_entry is not None
        # Verify polygon coordinate validity and point count
        assert len(poly_entry["x"]) >= 10
        assert len(poly_entry["y"]) >= 10

        # Verify active status according to user_polygons.flag switches
        is_active = any(name in p.get("name", "") for p in active_polys)
        assert is_active == should_be_active, f"Expected {name} active={should_be_active}, got {is_active}"

        # Verify specific bounding constraints
        if "Húnaflói" in name:
            assert np.max(poly_entry["y"]) <= 65.500001, "Húnaflói polygon must go no further North than 65.5°N"
        elif "Breiðafjörður" in name:
            assert np.min(poly_entry["x"]) >= -23.000001, "Breiðafjörður polygon must go no further West than 23.0°W"
        elif "Faxaflói" in name:
            assert np.min(poly_entry["x"]) >= -22.800001, "Faxaflói polygon must go no further West than 22.8°W"

        # Verify clean_mask correctly masks internal points
        lon_grid, lat_grid = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.05, LON_END=lon_pt + 0.05, LAT_START=lat_pt - 0.05, LAT_END=lat_pt + 0.05
        )
        mask = np.ones_like(lon_grid, dtype=int)
        cleaned = clean_mask(lon_grid, lat_grid, mask, [poly_entry])
        assert cleaned[1, 1] == 0, f"Point {lon_pt}, {lat_pt} should be masked to 0 inside {name}"


def test_brazil_polygons_loading_and_masking() -> None:
    """Test loading, active switches, and masking for Brazil coastal bays and Amazon Delta."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142

    brazil_expected = [
        ("Brazil - Amazon Delta", True, (-50.80, 0.20)),
        ("Brazil - Baja do Marajo", True, (-48.45, -1.00)),
        ("Brazil - Baja do Sao Marcos", True, (-44.45, -2.50)),
        ("Brazil - Baja de Sao Jose", True, (-43.95, -2.55)),
        ("Brazil - Bay of All Saints", True, (-38.65, -12.85)),
        ("Brazil - Guanabara Bay", True, (-43.15, -22.82)),
        ("Brazil - Septiba Bay", True, (-43.80, -22.98)),
        ("Brazil - Lagoa dos Patos", True, (-51.25, -31.10)),
    ]

    for name, should_be_active, (lon_pt, lat_pt) in brazil_expected:
        poly_entry = next(p for p in all_polys if name in p.get("name", ""))
        assert poly_entry is not None, f"Polygon {name} must be present in optional coastal polygons"
        assert len(poly_entry["x"]) >= 6
        assert len(poly_entry["y"]) >= 6

        is_active = any(name in p.get("name", "") for p in active_polys)
        assert is_active == should_be_active, f"Expected {name} active={should_be_active}, got {is_active}"

        # Test point masking
        lon_grid, lat_grid = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.05, LON_END=lon_pt + 0.05, LAT_START=lat_pt - 0.05, LAT_END=lat_pt + 0.05
        )
        mask = np.ones_like(lon_grid, dtype=int)
        cleaned = clean_mask(lon_grid, lat_grid, mask, [poly_entry])
        assert cleaned[1, 1] == 0, f"Point {lon_pt}, {lat_pt} should be masked to 0 inside {name}"

    # Specifically test that Baía da Ilha Grande point is also inside the Septiba Bay contour
    septiba_poly = next(p for p in all_polys if "Septiba Bay" in p.get("name", ""))
    lon_ig, lat_ig = create_regular_grid(
        NX=3, NY=3, LON_START=-44.35, LON_END=-44.25, LAT_START=-23.15, LAT_END=-23.05
    )
    mask_ig = np.ones_like(lon_ig, dtype=int)
    cleaned_ig = clean_mask(lon_ig, lat_ig, mask_ig, [septiba_poly])
    assert cleaned_ig[1, 1] == 0, "Baía da Ilha Grande point should be masked by Septiba Bay contour"


def test_argentina_polygons_loading_and_masking() -> None:
    """Test loading, active switches, and masking for Argentina coastal polygons (Samborombón Bay, Bahía Blanca, Bahía Anegada, Golfo Nuevo, Bahía de San Sebastián)."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142

    argentina_expected = [
        ("Argentina - Samborombón Bay", False, (-57.10, -35.90)),
        ("Argentina - Bahía Blanca", True, (-62.15, -39.00)),
        ("Argentina - Bahía Anegada", True, (-62.25, -40.30)),
        ("Argentina - Golfo Nuevo", True, (-64.65, -42.70)),
        ("Argentina - Bahía de San Sebastián", True, (-68.35, -53.20)),
    ]

    for name, should_be_active, (lon_pt, lat_pt) in argentina_expected:
        poly_entry = next(p for p in all_polys if name in p.get("name", ""))
        assert poly_entry is not None, f"Polygon {name} must be present in optional coastal polygons"
        assert len(poly_entry["x"]) >= 6
        assert len(poly_entry["y"]) >= 6

        is_active = any(name in p.get("name", "") for p in active_polys)
        assert is_active == should_be_active, f"Expected {name} active={should_be_active}, got {is_active}"

        # Test point masking
        lon_grid, lat_grid = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.05, LON_END=lon_pt + 0.05, LAT_START=lat_pt - 0.05, LAT_END=lat_pt + 0.05
        )
        mask = np.ones_like(lon_grid, dtype=int)
        cleaned = clean_mask(lon_grid, lat_grid, mask, [poly_entry])
        assert cleaned[1, 1] == 0, f"Point {lon_pt}, {lat_pt} should be masked to 0 inside {name}"

    # Specifically test that Golfo San José point is also enclosed in the Golfo Nuevo polygon
    gn_poly = next(p for p in all_polys if "Golfo Nuevo" in p.get("name", ""))
    lon_sj, lat_sj = create_regular_grid(
        NX=3, NY=3, LON_START=-64.38, LON_END=-64.28, LAT_START=-42.38, LAT_END=-42.28
    )
    mask_sj = np.ones_like(lon_sj, dtype=int)
    cleaned_sj = clean_mask(lon_sj, lat_sj, mask_sj, [gn_poly])
    assert cleaned_sj[1, 1] == 0, "Golfo San José point should be masked by Golfo Nuevo contour"

    # Specifically test that Bahía Anegada extends to the enclosing islands (e.g. San Blas / Isla del Jabalí point)
    anegada_poly = next(p for p in all_polys if "Bahía Anegada" in p.get("name", ""))
    lon_sb, lat_sb = create_regular_grid(
        NX=3, NY=3, LON_START=-62.25, LON_END=-62.15, LAT_START=-40.60, LAT_END=-40.50
    )
    mask_sb = np.ones_like(lon_sb, dtype=int)
    cleaned_sb = clean_mask(lon_sb, lat_sb, mask_sb, [anegada_poly])
    assert cleaned_sb[1, 1] == 0, "San Blas enclosing island point should be masked by Bahía Anegada contour"


def test_chili_polygons_loading_and_masking() -> None:
    """Test loading, active switches, and masking for Chili coastal polygons.

    Tests:
    - Chili - Magellan Strait to Beagle Channel (switch: 1 / on, incorporates Bahia Lomas)
    - Chili - Gulf of Penas (switch: 1 / on, extended south to land masses)
    - Chili - Aisen Fjord (switch: 1 / on)
    - Chili - Gulf of Corcovado (switch: 1 / on)
    - Chili - Gulf of Ancud (switch: 1 / on)
    - Chili - Reloncavi Estuary (switch: 1 / on)
    """
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    assert len(all_polys) == 164

    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)
    assert len(active_polys) == 142

    chili_expected = [
        ("Chili - Magellan Strait to Beagle Channel", True, (-70.90, -53.15)),
        ("Chili - Gulf of Penas", True, (-74.85, -47.25)),
        ("Chili - Aisen Fjord", True, (-73.00, -45.35)),
        ("Chili - Gulf of Corcovado", True, (-73.50, -43.35)),
        ("Chili - Gulf of Ancud", True, (-73.00, -42.10)),
        ("Chili - Reloncavi Estuary", True, (-72.40, -41.50)),
    ]

    for name, should_be_active, (lon_pt, lat_pt) in chili_expected:
        poly_entry = next(p for p in all_polys if name in p.get("name", ""))
        assert poly_entry is not None, f"Polygon {name} must be present in optional coastal polygons"
        assert len(poly_entry["x"]) >= 10
        assert len(poly_entry["y"]) >= 10

        is_active = any(name in p.get("name", "") for p in active_polys)
        assert is_active == should_be_active, f"Expected {name} active={should_be_active}, got {is_active}"

        # Test point masking
        lon_grid, lat_grid = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.05, LON_END=lon_pt + 0.05, LAT_START=lat_pt - 0.05, LAT_END=lat_pt + 0.05
        )
        mask = np.ones_like(lon_grid, dtype=int)
        cleaned = clean_mask(lon_grid, lat_grid, mask, [poly_entry])
        assert cleaned[1, 1] == 0, f"Point {lon_pt}, {lat_pt} should be masked to 0 inside {name}"

    # Specifically test that Bahia Lomas is included and masked by Magellan Strait to Beagle Channel
    mag_poly = next(p for p in all_polys if "Magellan Strait to Beagle Channel" in p.get("name", ""))
    lon_lomas, lat_lomas = create_regular_grid(
        NX=3, NY=3, LON_START=-69.15, LON_END=-69.05, LAT_START=-52.67, LAT_END=-52.57
    )
    mask_default = np.ones_like(lon_lomas, dtype=int)
    cleaned_lomas = clean_mask(lon_lomas, lat_lomas, mask_default, [mag_poly])
    assert cleaned_lomas[1, 1] == 0, "Bahia Lomas point should be masked by Magellan Strait to Beagle Channel"

    # Specifically test that Magellan Strait polygon contains multiple connected channels
    test_mag_points = [
        ("Punta Arenas", -70.90, -53.15),
        ("Canal Whiteside", -70.25, -53.92),
        ("Almirantazgo Fjord", -69.35, -54.36),
        ("Ushuaia Beagle Channel", -68.30, -54.81),
        ("Puerto Williams Beagle Channel", -67.62, -54.93),
        ("Seno Skyring", -71.90, -52.61),
        ("Seno Otway", -71.50, -53.00),
        ("Cockburn Channel", -71.46, -54.35),
        ("Cape Froward", -71.40, -53.88),
        ("Paso Tortuoso", -72.67, -53.49),
    ]
    for ch_name, lon_c, lat_c in test_mag_points:
        lon_g, lat_g = create_regular_grid(
            NX=3, NY=3, LON_START=lon_c - 0.05, LON_END=lon_c + 0.05, LAT_START=lat_c - 0.05, LAT_END=lat_c + 0.05
        )
        cleaned_mag = clean_mask(lon_g, lat_g, np.ones_like(lon_g, dtype=int), [mag_poly])
        assert cleaned_mag[1, 1] == 0, f"{ch_name} point ({lon_c}, {lat_c}) should be masked by Magellan Strait to Beagle Channel"

    # Specifically test that Gulf of Penas polygon extends south to land masses
    penas_poly = next(p for p in all_polys if "Gulf of Penas" in p.get("name", ""))
    test_penas_points = [
        ("Central Gulf of Penas", -74.85, -47.25),
        ("Southern Gulf of Penas extension", -74.90, -47.80),
        ("Approach to Guayaneco/Campana islands", -75.10, -48.00),
    ]
    for p_name, lon_p, lat_p in test_penas_points:
        lon_g, lat_g = create_regular_grid(
            NX=3, NY=3, LON_START=lon_p - 0.05, LON_END=lon_p + 0.05, LAT_START=lat_p - 0.05, LAT_END=lat_p + 0.05
        )
        cleaned_p = clean_mask(lon_g, lat_g, np.ones_like(lon_g, dtype=int), [penas_poly])
        assert cleaned_p[1, 1] == 0, f"{p_name} point ({lon_p}, {lat_p}) should be masked by Gulf of Penas"


def _name_index(names, key):
    """Return the index of the polygon whose header name contains ``key``."""
    return next(i for i, n in enumerate(names) if key in n)


def test_peru_sechura_polygon():
    """Test that the Peru - Bahía de Sechura polygon is present, active, and masks the bay interior."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)

    names = [p.get("name", "") for p in all_polys]
    assert _name_index(names, "Peru - Bahía de Sechura") == _name_index(names, "Chili - Reloncavi Estuary") + 1
    poly = next(p for p in all_polys if "Peru - Bahía de Sechura" in p.get("name", ""))
    assert any("Peru - Bahía de Sechura" in p.get("name", "") for p in active_polys)

    lon_pt, lat_pt = -81.05, -5.60
    lon_g, lat_g = create_regular_grid(
        NX=3, NY=3, LON_START=lon_pt - 0.05, LON_END=lon_pt + 0.05, LAT_START=lat_pt - 0.05, LAT_END=lat_pt + 0.05
    )
    cleaned = clean_mask(lon_g, lat_g, np.ones_like(lon_g, dtype=int), [poly])
    assert cleaned[1, 1] == 0


def test_ecuador_polygons():
    """Test that the Ecuador polygons follow Peru (south to north), are active, and mask their interiors."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)

    names = [p.get("name", "") for p in all_polys]
    peru_idx = _name_index(names, "Peru - Bahía de Sechura")
    assert _name_index(names, "Ecuador - Gulf of Guayaquil") == peru_idx + 1
    assert _name_index(names, "Ecuador - Cayapas-Mataje Estuary") == peru_idx + 2

    for name, (lon_pt, lat_pt) in {
        "Ecuador - Gulf of Guayaquil": (-80.40, -3.00),
        "Ecuador - Cayapas-Mataje Estuary": (-78.85, 1.25),
    }.items():
        assert any(name in p.get("name", "") for p in active_polys)
        poly = next(p for p in all_polys if name in p.get("name", ""))
        lon_g, lat_g = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.02, LON_END=lon_pt + 0.02, LAT_START=lat_pt - 0.02, LAT_END=lat_pt + 0.02
        )
        cleaned = clean_mask(lon_g, lat_g, np.ones_like(lon_g, dtype=int), [poly])
        assert cleaned[1, 1] == 0


def test_costa_rica_polygons():
    """Test that the Costa Rica polygons follow Ecuador (south to north), are active, and mask their interiors."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gridgen_data_dir = os.path.join(repo_root, "gridgen_data")

    all_polys = load_user_polygons(ref_dir=gridgen_data_dir, all_polygons=True)
    active_polys = load_user_polygons(ref_dir=gridgen_data_dir)

    names = [p.get("name", "") for p in all_polys]
    ecuador_idx = _name_index(names, "Ecuador - Cayapas-Mataje Estuary")
    assert _name_index(names, "Costa Rica - Golfo de Dulce") == ecuador_idx + 1
    assert _name_index(names, "Costa Rica - Gulf of Nicoya") == ecuador_idx + 2
    assert _name_index(names, "Costa Rica - Gulf of Papagayo") == ecuador_idx + 3
    assert _name_index(names, "Costa Rica - Gulf of Santa Elena") == ecuador_idx + 4
    assert _name_index(names, "Costa Rica - Salinas Bay") == ecuador_idx + 5

    for name, (lon_pt, lat_pt) in {
        "Costa Rica - Golfo de Dulce": (-83.27, 8.58),
        "Costa Rica - Gulf of Nicoya": (-84.90, 9.80),
        "Costa Rica - Gulf of Papagayo": (-85.76, 10.65),
        "Costa Rica - Gulf of Santa Elena": (-85.82, 10.93),
        "Costa Rica - Salinas Bay": (-85.72, 11.03),
    }.items():
        assert any(name in p.get("name", "") for p in active_polys)
        poly = next(p for p in all_polys if name in p.get("name", ""))
        lon_g, lat_g = create_regular_grid(
            NX=3, NY=3, LON_START=lon_pt - 0.02, LON_END=lon_pt + 0.02, LAT_START=lat_pt - 0.02, LAT_END=lat_pt + 0.02
        )
        cleaned = clean_mask(lon_g, lat_g, np.ones_like(lon_g, dtype=int), [poly])
        assert cleaned[1, 1] == 0
