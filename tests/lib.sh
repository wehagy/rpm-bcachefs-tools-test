# shellcheck shell=bash
# Sourced by every test
. /usr/share/beakerlib/beakerlib.sh || exit 1

# Every phase is a "Test" one: in BeakerLib a failure in "Setup" or "Cleanup"
# is only a warning.

# rlRun, but the first failure ends the test: without the mount, for example,
# the next steps would write to the wrong place
run() {
    rlRun "$@"
    rlGetPhaseState || rlDie "Stopped at the first failure"
}

# A new directory with a mount point, released at the end even after a failure
new_directory() {
    directory=$(mktemp -d -p /var/tmp) && cd "$directory" && mkdir mnt || return 1
    trap 'cd /; umount -q "$directory/mnt"; losetup -D; rm -r "$directory"' EXIT
}

# new_disk NAME SIZE: prints the device
new_disk() {
    truncate -s "$2" "$1" && losetup -f --show "$1"
}

save_sums() {
    (cd "$1" && find . -type f -exec sha256sum {} +) > sums && [ -s sums ] &&
        echo "$(wc -l < sums) files"
}

# Read from the disks, not from memory
check_sums() {
    sync && echo 3 > /proc/sys/vm/drop_caches || return 1
    (cd "$1" && sha256sum --quiet -c -) < sums
}
