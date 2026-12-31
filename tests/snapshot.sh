#!/bin/bash
. ./lib.sh

load() {
    fio --name=load --filename=mnt/data/fio --size=1G --rw=randwrite --bsrange=4k-64k \
        --ioengine=libaio --iodepth=64 --direct=1 --buffer_compress_percentage=30 \
        --verify=crc32c --verify_fatal=1 "$@"
}

rlJournalStart
    rlPhaseStartTest "Write under load, with encryption and compression"
        run "new_directory"
        disk=$(new_disk disk 8G) || rlDie "No loop device"
        run "mkfs.bcachefs --encrypted --no_passphrase --compression=zstd $disk"
        run "mount -t bcachefs $disk mnt"
        run "bcachefs subvolume create mnt/data"
        run "cp -r /usr/lib/modules/$(uname -r) mnt/data/modules"
        run "load"
        run "save_sums mnt/data"
    rlPhaseEnd

    rlPhaseStartTest "Change the original after the snapshot"
        run "bcachefs subvolume snapshot mnt/data mnt/snapshot"
        run "rm -r mnt/data/modules"
        run "load --randseed=2"
        run "umount mnt"
        run "fsck.bcachefs -n $disk"
        run "mount -t bcachefs $disk mnt"
        run "check_sums mnt/snapshot"
    rlPhaseEnd

    rlPhaseStartTest "Delete the original"
        run "bcachefs subvolume delete mnt/data"
        run "check_sums mnt/snapshot"
        run "umount mnt"
        run "fsck.bcachefs -n $disk"
    rlPhaseEnd
rlJournalEnd
