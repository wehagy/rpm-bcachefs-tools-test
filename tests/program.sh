#!/bin/bash
. /usr/share/beakerlib/beakerlib.sh || exit 1
. ./lib.sh

# Runs inside the virtual display
window() {
    protonplus & program=$!
    timeout 60 xdotool search --sync --onlyvisible --name ProtonPlus || return 1
    sleep 15
    import -window root "$1" || return 2
    kill -0 $program || return 3
    kill $program
}
export -f window

rlJournalStart
    rlPhaseStartTest "Command line"
        version=$(rpm -q --qf '%{VERSION}' protonplus)
        rlAssertEquals "Version of the program" "$(protonplus version)" "ProtonPlus $version"
    rlPhaseEnd

    rlPhaseStartTest "Window"
        rlRun "directory=$(mktemp -d -p /var/tmp)"
        export HOME=$directory GDK_BACKEND=x11 GSK_RENDERER=cairo
        rlRun "fake_steam"
        rlRun -s "xvfb-run -a -s '-screen 0 1280x1024x24' dbus-run-session -- bash -c 'window $directory/window.png'"
        # Only the program: the log has the other processes of the session too
        rlAssertNotGrep "(protonplus|\(process:).*(CRITICAL|cannot open|symbol lookup)" "$rlRun_LOG" -E
        # Kept with the results of the test
        rlFileSubmit "$directory/window.png" window.png
        colors=$(magick identify -format %k "$directory/window.png")
        rlAssertGreater "The window is not blank: $colors colors" "${colors:-0}" 500
        rlRun "rm -r $directory"
    rlPhaseEnd
rlJournalEnd
