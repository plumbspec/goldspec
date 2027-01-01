"""Test that the goldspec spec for the MCP/CLI seam is consistent."""

from pathlib import Path
from goldspec import check_spec_directory, conventions_for

# Define the path to the goldspec spec directory
REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "spec"

def test_goldspec_spec_is_consistent():
    """The goldspec spec directory should be consistent with itself."""
    conv = conventions_for(SPEC)
    # Check that siblings exist and are directories
    assert conv.siblings and all(Path(s).is_dir() for s in conv.siblings), (
        f"a sibling spec named in {SPEC}/goldspec.toml is not on disk: {conv.siblings}. This check "
        f"resolves cross-repository references against it, and without it four correct references "
        f"read as defined nowhere"
    )
    report = check_spec_directory(SPEC, conv, cited_from=REPO)
    assert report.ok, "the spec is not consistent with itself:\n  " + "\n  ".join(report.problems)
    assert report.checked, "a run that checked nothing is not a pass"