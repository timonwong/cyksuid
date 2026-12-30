from pathlib import Path



def test_uv_tools_run_through_python_modules():
    makefile = (Path(__file__).parent.parent / "Makefile").read_text()

    assert "uv run python -m pytest" in makefile
    assert "uv run python -m cython" in makefile
    assert "uv run pytest" not in makefile
    assert "uv run cython" not in makefile
