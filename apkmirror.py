import re
from dataclasses import dataclass
from typing import cast
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

from utils import download, get_html

BASE_URL = "https://www.apkmirror.com/"
API_URL = "https://www.apkmirror.com/wp-json/apkm/v1/app_exists/"
# Public API token used by the APKMirror "APK Toolbox for Google Play" app.
API_AUTH = "Basic YXBpLXRvb2xib3gtZm9yLWdvb2dsZS1wbGF5OkNiVVcgQVVMZyBNRVJXIHU4M3IgS0s0SCBEbmJL"


@dataclass
class Version:
    version: str
    package: str


@dataclass
class Variant:
    is_bundle: bool
    link: str
    architecture: str


class FailedToFindElement(Exception):
    def __init__(self, message=None) -> None:
        self.message = (
            f"Failed to find element{' ' + message if message is not None else ''}"  # noqa: E501
        )
        super().__init__(self.message)


class FailedToFetch(Exception):
    def __init__(self, url=None) -> None:
        self.message = f"Failed to fetch{' ' + url if url is not None else ''}"  # noqa: E501
        super().__init__(self.message)


def _api_app(package: str, version: str | None = None) -> dict | None:
    """Look up an app (optionally a specific version) through APKMirror's API.
    """
    pname: dict[str, str] = {"pname": package}
    if version:
        pname["version"] = version

    response = requests.post(
        API_URL,
        json={"pnames": [pname]},
        headers={
            "Authorization": API_AUTH,
            "User-Agent": "APKMirror/1.0",
        },
        timeout=60,
    )
    if response.status_code != 200:
        raise FailedToFetch(f"{API_URL}: {response.status_code}")

    entries = response.json().get("data") or []
    for entry in entries:
        if entry.get("pname") == package and entry.get("exists"):
            return entry
    return None


def get_latest_release(package: str) -> Version | None:
    """Return the newest release for a package from APKMirror's API."""
    entry = _api_app(package)
    if entry is None:
        return None

    release = entry.get("release") or {}
    version = release.get("version")
    if not version:
        return None

    return Version(version=version, package=package)


def download_apk(variant: Variant, path: str = "big_file.apkm"):
    """Download apk from the variant link"""
    url = variant.link

    response = get_html(url)
    if response.status_code != 200:
        raise FailedToFetch(f"{url}: {response.status_code}")

    response_body = BeautifulSoup(response.content, "html.parser")

    downloadButton = response_body.find("a", {"class": "downloadButton"})
    if downloadButton is None:
        downloadButton = response_body.find(
            "a", href=re.compile(r"/download/\?key=")
        )
    if downloadButton is None:
        raise FailedToFindElement("Download button")

    download_page_link = urljoin(
        BASE_URL, cast(Tag, downloadButton).attrs["href"]
    )

    download_page = get_html(download_page_link, referer=url)
    if download_page.status_code != 200:
        raise FailedToFetch(f"{download_page_link}: {download_page.status_code}")

    download_page_body = BeautifulSoup(download_page.content, "html.parser")

    direct_link = download_page_body.find("a", {"id": "download-link"})
    if direct_link is None:
        direct_link = download_page_body.find("a", {"rel": "nofollow"})
    if direct_link is None:
        direct_link = download_page_body.find(
            "a", href=re.compile(r"download\.php")
        )
    if direct_link is None:
        raise FailedToFindElement("download link")

    direct_link_href = cast(Tag, direct_link).attrs["href"]
    direct_link_url = urljoin(BASE_URL, direct_link_href)
    print(f"Direct link: {direct_link_url}")

    download(
        direct_link_url,
        path,
        use_scraper=True,
        headers={"Referer": download_page_link},
    )


def get_variants(version: Version) -> list[Variant]:
    if not version.package:
        raise FailedToFindElement("package for APKMirror API lookup")

    entry = _api_app(version.package, version.version)
    if entry is None:
        raise FailedToFetch(
            f"{version.package} {version.version} (not found on APKMirror)"
        )

    variants: list[Variant] = []
    for apk in entry.get("apks") or []:
        link = apk.get("link")
        if not link:
            continue

        download_types = [
            str(t).lower() for t in (apk.get("download_types") or [])
        ]
        is_bundle = "bundle" in download_types

        arches = apk.get("arches") or []
        description = str(apk.get("description") or "").lower()
        if "universal" in description or "universal" in arches:
            architecture = "universal"
        elif arches:
            architecture = "+".join(arches)
        else:
            architecture = "unknown"

        variants.append(
            Variant(
                is_bundle=is_bundle,
                link=urljoin(BASE_URL, link.lstrip("/")),
                architecture=architecture,
            )
        )

    return variants
