import re

from github import Asset, GithubRelease, list_releases
from utils import download

PATCHES_REPO = "MorpheApp/morphe-patches"
PATCHES_ASSET_REGEX = r"^patches.*\.mpp$"


def _find_asset(release: GithubRelease, regex: str) -> Asset | None:
    return next(
        (asset for asset in release.assets if re.search(regex, asset.name)),
        None,
    )


def find_latest_release_with_asset(
    repo: str,
    regex: str,
    include_prereleases: bool = False,
) -> GithubRelease | None:
    for release in list_releases(repo, include_prereleases=include_prereleases):
        if _find_asset(release, regex) is not None:
            return release
    return None


def download_release_asset(
    repo: str,
    regex: str,
    out_dir: str,
    filename: str | None = None,
    include_prereleases: bool = False,
    version: str | None = None,
    release: GithubRelease | None = None,
) -> GithubRelease:
    if release is not None:
        asset = _find_asset(release, regex)
        if asset is None:
            raise Exception(
                f"Failed to find asset matching {regex} on release {release.tag_name}"
            )
    else:
        releases = list_releases(repo, include_prereleases=include_prereleases)
        if not releases:
            raise Exception(f"No releases found for {repo}")

        if version is not None:
            releases = [r for r in releases if r.tag_name == version]
            if not releases:
                raise Exception(f"No release found for version {version}")

        for candidate in releases:
            asset = _find_asset(candidate, regex)
            if asset is not None:
                release = candidate
                break
        else:
            raise Exception(
                f"Failed to find asset matching {regex} on any release of {repo}"
            )

    assert release is not None
    download(
        asset.browser_download_url,
        f"{out_dir.rstrip('/')}/{filename or asset.name}",
    )
    return release


def download_apkeditor():
    print("Downloading apkeditor")
    download_release_asset("REAndroid/APKEditor", "APKEditor", "bins", "apkeditor.jar")


def download_morphe_cli(include_prereleases: bool = False):
    print("Downloading morphe cli")
    download_release_asset(
        "MorpheApp/morphe-cli",
        r"^morphe-desktop.*-all\.jar$",
        "bins",
        "morphe-cli.jar",
        include_prereleases=include_prereleases,
    )
