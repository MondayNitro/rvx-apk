from typing import Protocol

from apkmirror import Version
from utils import patch_apk


class AppConfig(Protocol):
    key: str
    name: str
    prefix: str


YOUTUBE_INCLUDES = [
    "Add to queue",
    "Ask flyout menu",
    "Bypass link redirects",
    "Bypass URL redirects",
    "Captions",
    "Change form factor",
    "Change start page",
    "Channel search",
    "Copy text",
    "Copy video link",
    "Disable continue watching prompt",
    "Disable fullscreen gestures",
    "Disable haptic feedback",
    "Disable player popup panels",
    "Disable playlist autoplay",
    "Disable rolling number animations",
    "Disable Shorts resuming on startup",
    "Disable sign in to TV popup",
    "Double tap to seek",
    "Download post images",
    "Downloads",
    "Enable Shorts scrolling in incognito",
    "Force original audio",
    "Fullscreen video scale",
    "Glass menus",
    "Hide ads",
    "Hide autoplay preview",
    "Hide end screen cards",
    "Hide end screen suggested video",
    "Hide info cards",
    "Hide layout components",
    "Hide player flyout menu components",
    "Hide player overlay buttons",
    "Hide related videos",
    "Hide Shorts components",
    "Hide video action buttons",
    "Liquid glass",
    "Loop video",
    "Miniplayer",
    "Mute button",
    "Navigation bar",
    "Open links externally",
    "Open post images in fullscreen",
    "Open shared links",
    "Open system share sheet",
    "Override YouTube Music buttons",
    "Picture-in-picture button",
    "Play all",
    "Playback speed",
    "Playlist cleanup",
    "Playlist improvements",
    "Playlist search",
    "Reload video",
    "Remove background playback restrictions",
    "Restore original titles",
    "Sanitize sharing links",
    "Save to watch later",
    "Seekbar",
    "Settings menu filter",
    'Shorts action buttons',
    "Shorts autoplay",
    "SponsorBlock",
    "Swipe controls",
    "Theme",
    "Translate live chat",
    "Translate posts",
    "Video ads",
    "Video quality",
]

YT_MUSIC_INCLUDES = [
    "Change miniplayer color",
    "Change start page",
    "Crossfade",
    "Disable dislike redirection",
    "Downloads",
    "Enable exclusive audio playback",
    "Enable forced miniplayer",
    "Enable audio/video switch",
    "Force original audio",
    "Hide ads",
    "Hide buttons",
    "Hide filter bar",
    "Hide flyout menu components",
    "Hide layout components",
    "Hide music action buttons",
    "Miniplayer previous and next buttons",
    "Navigation bar",
    "Play albums songs",
    "Playback speed",
    "Remove background playback restrictions",
    "Sanitize sharing links",
    "Settings menu filter",
    "SponsorBlock",
    "Theme",
    "Third-party lyrics",
]

MICROG_EXTRAS = [
    "MicroG support",
    "Spoof video streams",
]

PATCH_TABLE: dict[str, dict[str, list[str]]] = {
    "youtube": {
        "base": YOUTUBE_INCLUDES,
        "microg": MICROG_EXTRAS + YOUTUBE_INCLUDES,
    },
    "music": {
        "base": YT_MUSIC_INCLUDES,
        "microg": MICROG_EXTRAS + YT_MUSIC_INCLUDES,
    },
}


def build_apks(latest_version: Version, app: AppConfig):
    apk = "big_file_merged.apk"
    patches = "bins/patches.mpp"
    cli = "bins/morphe-cli.jar"

    table = PATCH_TABLE[app.key]
    v = latest_version.version

    patch_apk(
        cli,
        patches,
        apk,
        apk_dir=app.name,
        includes=table["base"],
        out=f"{app.prefix}-morphe-v{v}.apk",
    )

    patch_apk(
        cli,
        patches,
        apk,
        apk_dir=app.name,
        includes=table["microg"],
        out=f"{app.prefix}-microg-morphe-v{v}.apk",
    )
