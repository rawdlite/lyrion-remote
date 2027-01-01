from importlib.metadata import version

from lyrionRemote import __version__


def test_package_version_matches_metadata():
    assert __version__ == version("lyrionRemote")
