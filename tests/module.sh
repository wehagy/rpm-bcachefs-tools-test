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
    rlPhaseStartTest "Census: what a build of the module opens and runs"
        kmod=$(basename /usr/src/bcachefs-*) && kmod=${kmod#bcachefs-}
        kver=$(uname -r)
        rlRun "dkms unbuild -m bcachefs -v $kmod -k $kver > /dev/null 2>&1" 0-255
        strace -f --seccomp-bpf -qq -e trace=execve,openat -o "|awk -F'\"' '!s[\$2]++ {print \$2}' > /var/tmp/trace" \
            dkms build -m bcachefs -v "$kmod" -k "$kver" 2>&1 | tail -n 5
        rlRun "dkms status -m bcachefs"
        grep '^/' /var/tmp/trace | grep -vE '^/(proc|dev|tmp|sys|var|run)' | sort -u | while read -r p; do
            if [ -f "$p" ]; then readlink -f "$p"; fi
        done | sort -u > /var/tmp/files
        echo "CENSUS files $(wc -l < /var/tmp/files)"
        xargs -d '\n' rpm -qf --qf '%{NAME}\n' < /var/tmp/files 2>/dev/null | sort | uniq -c | sed 's/^/CENSUS PKG /'
        grep -E '^/usr/(s?bin|libexec)/' /var/tmp/files | tr '\n' ' ' | fold -w 900 | sed 's/^/CENSUS RUN /'
        echo
        grep -E 'clang|llvm|perl|python' /var/tmp/files | head -n 40 | sed 's/^/CENSUS LLVM /'
        rlRun "dkms install -m bcachefs -v $kmod -k $kver > /dev/null 2>&1" 0-255
    rlPhaseEnd
rlJournalEnd
