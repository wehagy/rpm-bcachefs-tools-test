#!/bin/bash
. ./lib.sh

rlJournalStart
    rlPhaseStartTest "Write to two devices, two copies of the data"
        run "new_directory"
        disk1=$(new_disk disk1 4G) || rlDie "No loop device"
        disk2=$(new_disk disk2 4G) || rlDie "No loop device"
        run "mkfs.bcachefs --replicas=2 $disk1 $disk2"
        run "mount -t bcachefs $disk1:$disk2 mnt"
        run "cp -r /usr/lib/modules/$(uname -r) mnt/"
        run "save_sums mnt"
        run "umount mnt"
    rlPhaseEnd

    rlPhaseStartTest "Read with garbage over most of one device"
        run "dd if=/dev/urandom of=$disk2 bs=1M seek=64 count=3072 conv=fsync"
        run "mount -t bcachefs $disk1:$disk2 mnt"
        run "check_sums mnt"
    rlPhaseEnd

    rlPhaseStartTest "Repair"
        run "bcachefs scrub mnt" 2 "Errors found, all of them corrected"
        run "bcachefs scrub mnt" 0 "No errors left"
        run "check_sums mnt"
        run "umount mnt"
        run "fsck.bcachefs -n $disk1 $disk2"
    rlPhaseEnd
rlJournalEnd
