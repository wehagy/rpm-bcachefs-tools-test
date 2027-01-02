#!/bin/bash
. /usr/share/beakerlib/beakerlib.sh || exit 1
. ./lib.sh

# Each one is opened by the action of the same name
export SCREENS="preferences help about"

# Runs under Xvfb. A screen is opened by the program's own action, without
# clicks, so a new layout does not break the test
screens() {
    id=com.vysp3r.ProtonPlus
    protonplus & program=$!
    timeout 60 xdotool search --sync --onlyvisible --name ProtonPlus || return 1
    xdotool mousemove 1270 1010
    sleep 15
    import -window root "$1/welcome.png" || return 2
    xdotool key Escape
    sleep 3
    import -window root "$1/tools.png"
    # The actions of the running program; gapplication only lists the desktop file's
    gdbus call --session --dest $id --object-path "/${id//.//}" --method org.gtk.Actions.List > "$1/actions" || return 4
    for screen in $SCREENS; do
        grep -q "'$screen'" "$1/actions" || continue
        gapplication action $id $screen
        sleep 4
        import -window root "$1/$screen.png"
        xdotool key Escape
        sleep 3
    done
    kill -0 $program || return 3
    kill $program
}
export -f screens

# The window is kept as a test artifact, without the empty screen around it
check_screen() {
    rlRun "magick '$directory/$1.png' -bordercolor black -border 1 -trim +repage '$directory/$1-window.png'"
    rlFileSubmit "$directory/$1-window.png" "$1.png"
    colors=$(magick identify -format %k "$directory/$1.png")
    rlAssertGreater "The screen is not blank: $colors colors" "${colors:-0}" 300
}

rlJournalStart
    rlPhaseStartTest "Command line"
        version=$(rpm -q --qf '%{VERSION}' protonplus)
        rlAssertEquals "Version of the program" "$(protonplus version)" "ProtonPlus $version"
    rlPhaseEnd

    rlPhaseStartTest "Window"
        rlRun "directory=$(mktemp -d -p /var/tmp)"
        export HOME=$directory GDK_BACKEND=x11 GSK_RENDERER=cairo
        rlRun "fake_steam"
        rlRun -s "xvfb-run -a -s '-screen 0 1280x1024x24' dbus-run-session -- bash -c 'screens $directory'"
        # Only the program: the log has the other processes of the session too
        rlAssertNotGrep "(protonplus|\(process:).*(CRITICAL|cannot open|symbol lookup)" "$rlRun_LOG" -E
        rlAssertGrep "'quit'" "$directory/actions"
        check_screen welcome
        check_screen tools
    rlPhaseEnd

    for screen in $SCREENS; do
        rlPhaseStartTest "${screen^} screen"
            if ! grep -q "'quit'" "$directory/actions"; then
                rlFail "The program did not tell its actions"
            elif grep -q "'$screen'" "$directory/actions"; then
                check_screen $screen
                # 0 is the same picture: the dialog did not open over the window
                change=$(magick compare -metric RMSE "$directory/tools.png" "$directory/$screen.png" null: 2>&1 | sed 's/.*(\(.*\))/\1/')
                rlRun "awk 'BEGIN { exit !($change > 0.01) }'" 0 "The screen opened: $change"
            else
                # Not a defect of the package, so the update is not held
                rlLogWarning "SKIP: this version has no $screen action"
            fi
        rlPhaseEnd
    done

    rlPhaseStartCleanup
        rlRun "rm -r $directory"
    rlPhaseEnd
rlJournalEnd
