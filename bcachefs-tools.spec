# While there are no observable issues with LTO, Kent thinks it's bad,
# so disable for now until more testing can be done.
%global _lto_cflags %{nil}

# What DKMS registers the module as, and the name of its source directory: with
# the release, each package build has a directory of its own, without old files.
%define kmodver %{version}-%{release}

%define make_opts VERSION="%{version}" DKMS_VERSION="%{kmodver}" BUILD_VERBOSE=1 PREFIX=%{_prefix} ROOT_SBINDIR=%{_sbindir}

Name:           bcachefs-tools
Version:        1.40.2
Release:        %autorelease
Summary:        Userspace tools for bcachefs

# bcachefs is GPL-2.0-only, its udev rule GPL-2.0-or-later and its SipHash
# BSD-3-Clause. The others come from the Rust crates: compare them with the
# output of %%cargo_license_summary in the build log, which also lists crates
# for other systems (BSL-1.0 is only for Windows). Unicode-DFS-2016 is for the
# tables in regex-syntax, which its Cargo.toml does not declare.
License:        GPL-2.0-only AND GPL-2.0-or-later AND 0BSD AND Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND ISC AND MIT AND Unicode-3.0 AND Unicode-DFS-2016 AND (0BSD OR MIT OR Apache-2.0) AND (Apache-2.0 OR MIT) AND (Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT) AND (BSD-2-Clause OR Apache-2.0 OR MIT) AND (BSD-3-Clause OR MIT OR Apache-2.0) AND (MIT OR Zlib OR Apache-2.0) AND (Unlicense OR MIT)
URL:            https://bcachefs.org/
Source0:        https://evilpiepirate.org/%{name}/%{name}-vendored-%{version}.tar.zst
Source1:        https://evilpiepirate.org/%{name}/%{name}-vendored-%{version}.tar.sign
Source2:        https://git.kernel.org/pub/scm/docs/kernel/pgpkeys.git/plain/keys/13AB336D8DCA6E76.asc

# Always build the kernel module locally, never download a prebuilt one
Patch0:         bcachefs-tools-no-prebuilt-dkms.patch

BuildRequires:  dkms-rpm-macros
BuildRequires:  gcc
BuildRequires:  strace
BuildRequires:  openpgpverify
BuildRequires:  make
BuildRequires:  pkgconfig(blkid)
BuildRequires:  pkgconfig(dracut)
BuildRequires:  pkgconfig(liblz4)
BuildRequires:  pkgconfig(liburcu)
BuildRequires:  pkgconfig(libzstd)
BuildRequires:  pkgconfig(systemd)
BuildRequires:  pkgconfig(udev)
BuildRequires:  pkgconfig(zlib)
BuildRequires:  systemd-rpm-macros

BuildRequires:  cargo-rpm-macros
BuildRequires:  cargo
BuildRequires:  rust
BuildRequires:  clang-devel

Requires:       (dkms-bcachefs = %{version}-%{release} if kernel-core%{?_isa})

%description
The bcachefs-tools package provides all the userspace programs needed to create,
check, modify and correct any inconsistencies in the bcachefs filesystem.

%files
%license COPYING
%license LICENSE.rust-deps
%license cargo-vendor.txt
%license COPYING.rust-dependencies
%doc doc/bcachefs-principles-of-operation.tex
%doc doc/bcachefs.5.rst.tmpl
%{_sbindir}/bcachefs
%{_sbindir}/mount.bcachefs
%{_sbindir}/fsck.bcachefs
%{_sbindir}/mkfs.bcachefs
%{_mandir}/man8/bcachefs.8*
%{_udevrulesdir}/64-bcachefs.rules
%{_unitdir}/bcachefs-wait-devices@.service
%{_systemdgeneratordir}/bcachefs-mount-generator
%{_prefix}/lib/dracut/modules.d/90bcachefs/
%{bash_completions_dir}/bcachefs
%{_sbindir}/mount.fuse.bcachefs
%{_sbindir}/mount.fuseblk.bcachefs
%{_sbindir}/fsck.fuse.bcachefs
%{_sbindir}/fsck.fuseblk.bcachefs
%{_sbindir}/mkfs.fuse.bcachefs
%{_sbindir}/mkfs.fuseblk.bcachefs

%package -n dkms-bcachefs
Summary:        Bcachefs kernel module managed by DKMS
Requires:       cargo
Requires:       clang-libs
Requires:       diffutils
# Older ones do not rebuild the module for every kernel after an update
Requires:       dkms >= 3.5.0
Requires(post): dkms
Requires(preun): dkms
Requires:       kernel-devel
Requires:       gcc
Requires:       make
Requires:       python3
Requires:       rust
Requires:       rust-src

Requires:       %{name} = %{version}-%{release}

BuildArch:      noarch

%description -n dkms-bcachefs
This package is an implementation of bcachefs built using DKMS to offer the kernel
module to mount, create, check, modify and correct any inconsistencies in the bcachefs
filesystem.

%preun -n dkms-bcachefs
%dkms_preun -m bcachefs -v %{kmodver}

%post -n dkms-bcachefs
%dkms_post -m bcachefs -v %{kmodver}

%files -n dkms-bcachefs
%license COPYING
%{_usrsrc}/bcachefs-%{kmodver}/

%prep
# Verify the integrity of the sources
zstdcat '%{SOURCE0}' | %{openpgpverify} --keyring='%{SOURCE2}' --signature='%{SOURCE1}' --data=-
%autosetup -p1
# Nothing calls it after the patch
rm fs/scripts/fetch-module.sh

%build
# The makefile runs cargo with the RUSTFLAGS rpm exports. Not %%cargo_prep: it
# would replace upstream's .cargo/config.toml, which the build needs.
export CARGO_NET_OFFLINE=true
strace -f --seccomp-bpf -qq -e trace=execve,openat -o "|awk -F'\"' '!s[\$2]++ {print \$2}' > $HOME/trace.build" %make_build %{make_opts}
%{cargo_license_summary}
%{cargo_license} > LICENSE.rust-deps
%cargo_vendor_manifest

%install
export CARGO_NET_OFFLINE=true
strace -f --seccomp-bpf -qq -e trace=execve,openat -o "|awk -F'\"' '!s[\$2]++ {print \$2}' > $HOME/trace.install" %make_install %{make_opts}

# Census: the packages whose files were opened or run
for t in build install; do
    grep '^/' $HOME/trace.$t | grep -vE "^($PWD|%{buildroot}|/proc|/dev|/tmp|/sys)" | sort -u | while read -r p; do if [ -f "$p" ]; then readlink -f "$p"; fi; done | sort -u > $HOME/files.$t || :
    echo "CENSUS-$t files $(wc -l < $HOME/files.$t)"
    xargs -d '\n' rpm -qf --qf '%%{NAME}\n' < $HOME/files.$t 2>/dev/null | sort | uniq -c | sed "s/^/CENSUS-$t PKG /" || :
    grep -E '^/usr/(s?bin|libexec)/' $HOME/files.$t | tr '\n' ' ' | fold -w 900 | sed "s/^/CENSUS-$t RUN /" || :
    echo
    grep -E 'clang|llvm' $HOME/files.$t | head -40 | sed "s/^/CENSUS-$t LLVM /" || :
done

# Purge debian stuff
rm -rfv %{buildroot}/%{_datadir}/initramfs-tools

%changelog
%autochangelog
