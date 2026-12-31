#!/bin/bash
. ./lib.sh

rlJournalStart
    rlPhaseStartTest "Save the data"
        run "new_directory"
        disk=$(new_disk disk 8G) || rlDie "No loop device"
        run "mkfs.bcachefs $disk"
        run "mount -t bcachefs $disk mnt"
        run "cp -r /usr/lib/modules/$(uname -r) mnt/"
        run "save_sums mnt"
        run "sync -f mnt"
    rlPhaseEnd

    rlPhaseStartTest "Stop in the middle of the writes, without saving the journal"
        fio --name=load --filename=mnt/fio --size=2G --rw=randwrite --bs=4k \
            --ioengine=libaio --iodepth=64 --direct=1 --time_based --runtime=60 &
        fio=$!
        sleep 10
        run "kill -0 $fio" 0 "Still writing"
        run "xfs_io -x -c shutdown mnt"
        run "wait $fio" 1-255 "The writes were interrupted"
        run "umount mnt"
    rlPhaseEnd

    rlPhaseStartTest "Recover"
        run "mount -t bcachefs $disk mnt"
        run "check_sums mnt"
        run "umount mnt"
        run "fsck.bcachefs -n $disk"
    rlPhaseEnd
rlJournalEnd
