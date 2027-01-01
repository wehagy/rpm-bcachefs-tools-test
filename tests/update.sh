#!/bin/bash
# Upgrade path: from the published packages to the one under test
. /usr/share/beakerlib/beakerlib.sh || exit 1

rlJournalStart
    rlPhaseStartTest "Keep the package under test"
        new=$(rpm -q protonplus)
        rlRun "directory=$(mktemp -d -p /var/tmp)"
        rlRun "dnf -y download --destdir $directory $new"
        rlRun "ls $directory/$new.rpm" || rlDie "No package to update to"
    rlPhaseEnd

    rlPhaseStartTest "Find the published packages"
        rlRun "dnf -y copr enable wehagy/protonplus"
        # Copr prunes old builds, and not every arch has both packages
        old_packages=$(dnf -q repoquery --repo='copr:*:wehagy:protonplus' --latest-limit=1 \
            --arch="$(uname -m)" --qf '%{name}-%{version}-%{release}\n' protonplus protonplus-next)
        rlRun "[ -n '$old_packages' ]" 0 "Found: ${old_packages//$'\n'/ }" || rlDie "Nothing to update from"
    rlPhaseEnd

    for old in $old_packages; do
        rlPhaseStartTest "From $old"
            rlRun "dnf -y remove protonplus"
            rlRun "dnf -y copr enable wehagy/protonplus"
            rlRun "dnf -y --setopt=obsoletes=False install $old"
            rlRun "rpm -q $old"
            rlRun "dnf -y copr disable wehagy/protonplus"
            rlRun "dnf -y upgrade $directory/$new.rpm"
            rlAssertEquals "Only the new package" "$(rpm -qa 'protonplus*' | grep -v -e debug)" "$new"
            rlRun "rpm -V protonplus"
            rlRun "protonplus version"
        rlPhaseEnd
    done

    rlPhaseStartTest "Clean"
        rlRun "rm -r $directory"
    rlPhaseEnd
rlJournalEnd
