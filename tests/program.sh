#!/bin/bash
. /usr/share/beakerlib/beakerlib.sh || exit 1

rlJournalStart
    rlPhaseStartTest "Command line"
        version=$(rpm -q --qf '%{VERSION}' protonplus)
        rlAssertEquals "Version of the program" "$(protonplus version)" "ProtonPlus $version"
    rlPhaseEnd

    rlPhaseStartTest "Window"
        rlRun -s "GDK_BACKEND=x11 GSK_RENDERER=cairo xvfb-run -a dbus-run-session -- bash -c '
            protonplus & program=\$!
            timeout 60 xdotool search --sync --onlyvisible --name ProtonPlus || exit 1
            sleep 10
            kill -0 \$program || exit 2
            kill \$program'"
        rlAssertNotGrep "CRITICAL|cannot open|symbol lookup" "$rlRun_LOG" -E
    rlPhaseEnd
rlJournalEnd
