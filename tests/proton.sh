#!/bin/bash
. /usr/share/beakerlib/beakerlib.sh || exit 1
. ./lib.sh

rlJournalStart
    rlPhaseStartTest "Find Steam"
        rlRun "directory=$(mktemp -d -p /var/tmp)"
        export HOME=$directory
        tools=$HOME/.local/share/Steam/compatibilitytools.d
        rlRun "fake_steam"
        rlRun -s "protonplus list"
        rlAssertGrep "steam-system" "$rlRun_LOG"
    rlPhaseEnd

    rlPhaseStartTest "Download and install Proton-GE"
        rlRun "protonplus install steam-system proton-ge latest"
        rlRun "cat '$tools'/*/version"
        rlRun "test -x '$tools'/*/proton"
        rlRun "test -s '$tools'/*/compatibilitytool.vdf"
        rlRun -s "protonplus list steam-system"
        rlAssertGrep "GE-Proton" "$rlRun_LOG"
    rlPhaseEnd

    rlPhaseStartTest "Remove it"
        rlRun "protonplus uninstall steam-system proton-ge all"
        rlRun "[ -z \"\$(ls -A '$tools')\" ]" 0 "Nothing left"
        rlRun "rm -r $directory"
    rlPhaseEnd
rlJournalEnd
