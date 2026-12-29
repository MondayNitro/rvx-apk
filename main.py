from dataclasses import dataclass
import argparse
import os
import shutil
import zipfile

import apkmirror
from apkmirror import Version, Variant
from build_variants import build_apks
from constants import REPO
from download_bins import (
    PATCHES_ASSET_REGEX,
    PATCHES_REPO,
    download_apkeditor,
    download_morphe_cli,
    download_release_asset,
    find_latest_release_with_asset,
)
import github
from utils import panic, merge_apk, publish_release


@dataclass(frozen=True)
class App:
    key: str
    name: str
    package: str
    prefix: str


FILES_TO_KEEP = {
    "base.apk",
    "split_config.arm64_v8a.apk",
    "split_config.en.apk",
    "split_config.xhdpi.apk",
    "split_config.xxhdpi.apk",
}


APPS: dict[str, App] = {
    "youtube": App(
        key="youtube",
        name="YouTube",
        package="com.google.android.youtube",
        prefix="youtube",
    ),
    "music": App(
        key="music",
        name="YouTube-Music",
        package="com.google.android.apps.youtube.music",
        prefix="youtube-music",
    ),
}


def get_new_morphe_patches_release() -> github.GithubRelease | None:
    release = find_latest_release_with_asset(
        PATCHES_REPO, PATCHES_ASSET_REGEX, include_prereleases=True
    )
    if release is None:
        panic("Failed to fetch the latest morphe patches version")
        return None

    if github.get_release_by_tag(REPO, release.tag_name) is not None:
        print(f"Release {release.tag_name} already exists, nothing to do")
        return None

    return release


def keep_files_recursively(directory: str, files_to_keep: set[str]):
    for root, _, files in os.walk(directory):
        for file in files:
            if file not in files_to_keep:
                os.remove(os.path.join(root, file))


def cleanup_workdir():
    """Remove leftovers so building several apps in one run doesn't mix files."""
    for f in ("big_file.apkm", "big_file_merged.apk", "big_file.apks", "big_file.zip"):
        if os.path.exists(f):
            os.remove(f)
    if os.path.isdir("big_file"):
        shutil.rmtree("big_file")


def build_app(app: App, latest_version: Version) -> list[str]:
    """Download, merge and patch one app. Returns the files to publish."""
    print(f"[{app.key}] Building {latest_version.version}")
    cleanup_workdir()

    variants: list[Variant] = apkmirror.get_variants(latest_version)

    download_link: Variant | None = None
    for variant in variants:
        if variant.is_bundle and variant.architecture == "universal":
            download_link = variant
            break

    if download_link is None:
        bundle_variants = [v for v in variants if v.is_bundle]
        if not bundle_variants:
            raise Exception(f"[{app.key}] Bundle not Found")

        fallback = next((v for v in bundle_variants if v.architecture == "arm64-v8a"), None)
        download_link = fallback or bundle_variants[0]
        print(f"Universal bundle not found, falling back to {download_link.architecture}")

    apkmirror.download_apk(download_link)
    if not os.path.exists("big_file.apkm"):
        panic("Failed to download apk")

    with zipfile.ZipFile("big_file.apkm", "r") as zip_ref:
        zip_ref.extractall("big_file")

    keep_files_recursively("big_file", FILES_TO_KEEP)
    merge_apk("big_file")

    shutil.make_archive("big_file", "zip", "big_file")
    os.rename("big_file.zip", "big_file.apks")
    shutil.rmtree("big_file")

    build_apks(latest_version, app)

    bundle_name = f"{app.prefix}-bundle-v{latest_version.version}.apks"
    os.rename("big_file.apks", bundle_name)

    return [
        f"{app.prefix}-morphe-v{latest_version.version}.apk",
        f"{app.prefix}-microg-morphe-v{latest_version.version}.apk",
        bundle_name,
    ]


def release(
    builds: list[tuple[App, Version]], morphe_release: github.GithubRelease
):
    """Build every app in `builds` and publish ONE release tagged with the patches version."""
    print(f"New patches version found: {morphe_release.tag_name}")

    download_apkeditor()
    download_morphe_cli(include_prereleases=True)

    print("Downloading patches")
    download_release_asset(
        PATCHES_REPO,
        PATCHES_ASSET_REGEX,
        "bins",
        "patches.mpp",
        include_prereleases=True,
        release=morphe_release,
    )

    files: list[str] = []
    for app, version in builds:
        files += build_app(app, version)

    built_from = "\n".join(f"- {app.name} {version.version}" for app, version in builds)
    message: str = f"""
Changelogs:
[morphe-{morphe_release.tag_name}]({morphe_release.html_url})

Built from:
{built_from}
"""

    tag = morphe_release.tag_name
    publish_release(tag, files, message, tag)


def main():
    morphe_release = get_new_morphe_patches_release()
    if morphe_release is None:
        return

    builds: list[tuple[App, Version]] = []
    for app in APPS.values():
        latest_version = apkmirror.get_latest_release(app.package)
        if latest_version is None:
            raise Exception(f"[{app.key}] Could not find the latest version")

        builds.append((app, latest_version))

    release(builds, morphe_release)


def manual(youtube_version: str, music_version: str):
    if not youtube_version and not music_version:
        raise Exception("Provide at least one of --youtube / --music.")

    morphe_release = get_new_morphe_patches_release()
    if morphe_release is None:
        return

    builds: list[tuple[App, Version]] = []
    for app, version in (
        (APPS["youtube"], youtube_version),
        (APPS["music"], music_version),
    ):
        if not version:
            continue
        builds.append((app, Version(version=version, package=app.package)))

    release(builds, morphe_release)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Morphe APK")
    parser.add_argument(
        "--mode",
        choices=("auto", "manual"),
        default="auto",
        help="Build latest versions automatically or use explicit versions",
    )
    parser.add_argument("--youtube", default="", help="YouTube version for manual mode")
    parser.add_argument("--music", default="", help="YouTube Music version for manual mode")

    args = parser.parse_args()

    if args.mode == "auto":
        main()
    else:
        manual(args.youtube, args.music)
