# shellcheck shell=bash
# ProtonPlus takes Steam as installed when these files exist
fake_steam() {
    mkdir -p "$HOME/.local/share/Steam" &&
        touch "$HOME/.local/share/Steam/"{steamclient.dll,steamclient64.dll}
}
