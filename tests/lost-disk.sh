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

    rlPhaseStartTest "Read without one of them"
        run "losetup -d $disk2"
        run "rm disk2"
        run "mount -t bcachefs -o degraded $disk1 mnt"
        run "check_sums mnt"
    rlPhaseEnd

    rlPhaseStartTest "Put a new one in its place"
        disk3=$(new_disk disk3 4G) || rlDie "No loop device"
        run "bcachefs device add mnt $disk3"
        run "bcachefs device remove 1 mnt"
        run "bcachefs reconcile wait -t replicas mnt"
        run "umount mnt"
    rlPhaseEnd

    rlPhaseStartTest "The new one alone has everything"
        run "fsck.bcachefs -n $disk1 $disk3"
        # mount finds the other device by itself if it is still there
        run "losetup -d $disk1"
        run "mount -t bcachefs -o degraded $disk3 mnt"
        run "check_sums mnt"
        run "umount mnt"
    rlPhaseEnd
rlJournalEnd
