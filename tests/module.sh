#!/bin/bash
# Installing the package may bring a newer kernel than the running one
if [ "$TMT_REBOOT_COUNT" = 0 ]; then
    exec tmt-reboot
fi

. ./lib.sh

rlJournalStart
    rlPhaseStartTest "Load the module of the package"
        rlShowRunningKernel
        version=$(rpm -q --qf '%{VERSION}' dkms-bcachefs)
        # The log of the build is lost with the machine: keep it on failure
        rlRun "modprobe bcachefs" || rlDie "The module did not load" /var/lib/dkms/bcachefs/*/build/make.log
        rlAssertEquals "Version of the module" "$(modinfo -F version bcachefs)" "$version"
        run "bcachefs version | grep -F $version"
        rlRun "rpm -q perl clang-devel llvm-devel clang llvm-static clang-libs python3 dkms rust kernel-devel" 0-20
        rlRun "grep -E 'fetch-module|prebuilt|BINDGEN|LD ' /var/lib/dkms/bcachefs/*/*/*/log/make.log | tail -n 15" 0-1
    rlPhaseEnd

    rlPhaseStartTest "Write to two devices, two copies of the data"
        run "new_directory"
        disk1=$(new_disk disk1 4G) || rlDie "No loop device"
        disk2=$(new_disk disk2 4G) || rlDie "No loop device"
        run "mkfs.bcachefs --replicas=2 $disk1 $disk2"
        run "mount -t bcachefs $disk1:$disk2 mnt"
        run "cp -r /usr/share/doc /usr/lib/modules/$(uname -r) mnt/"
        run "save_sums mnt"
        run "umount mnt"
    rlPhaseEnd

    rlPhaseStartTest "Read it back"
        run "fsck.bcachefs -n $disk1 $disk2"
        run "mount -t bcachefs $disk1:$disk2 mnt"
        run "check_sums mnt"
        run "umount mnt"
    rlPhaseEnd
rlJournalEnd
