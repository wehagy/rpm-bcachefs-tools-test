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
Summary:        Tools to manage bcachefs filesystems
# Rust parts FTBFS on 32-bit arches
ExcludeArch:    %{ix86} %{arm32}
# FTBFS: the io-uring crate has no s390x bindings
ExcludeArch:    s390x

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

BuildRequires:  cargo
BuildRequires:  cargo-rpm-macros
# bindgen runs clang and loads libclang; the -devel packages are not needed
BuildRequires:  clang
BuildRequires:  clang-libs
BuildRequires:  dkms-rpm-macros
BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  openpgpverify
BuildRequires:  rust
BuildRequires:  systemd-rpm-macros

BuildRequires:  pkgconfig(blkid)
BuildRequires:  pkgconfig(dracut)
BuildRequires:  pkgconfig(liblz4)
BuildRequires:  pkgconfig(liburcu)
BuildRequires:  pkgconfig(libzstd)
BuildRequires:  pkgconfig(systemd)
BuildRequires:  pkgconfig(udev)
BuildRequires:  pkgconfig(zlib)

Requires:       (dkms-bcachefs = %{version}-%{release} if kernel-core%{?_isa})

# Fedora ships the FUSE commands separately, and may still update them
Provides:       fuse-bcachefs = %{version}-%{release}
Obsoletes:      fuse-bcachefs < %{version}-%{release}

%description
bcachefs is a copy-on-write filesystem for Linux, with checksums, compression,
encryption, snapshots and support for multiple devices.

These are the tools to create, mount, check and repair it.

%package -n dkms-bcachefs
Summary:        Bcachefs kernel module, built with DKMS
BuildArch:      noarch

Requires:       %{name} = %{version}-%{release}
Requires:       cargo
Requires:       clang-libs
Requires:       diffutils
# Older ones do not rebuild the module for every kernel after an update
Requires:       dkms >= 3.5.0
Requires(post): dkms
Requires(preun): dkms
Requires:       gcc
Requires:       kernel-devel
Requires:       make
Requires:       rust
Requires:       rust-src

%description -n dkms-bcachefs
bcachefs is no longer part of the Linux kernel and now comes as a separate
module. DKMS compiles it during installation and again for each new kernel.

%prep
# Verify the authenticity and integrity of the sources
zstdcat '%{SOURCE0}' | %{openpgpverify} --keyring='%{SOURCE2}' --signature='%{SOURCE1}' --data=-
%autosetup -p1
# Nothing calls it after the patch
rm fs/scripts/fetch-module.sh

%build
# No %%cargo_prep: it would delete upstream's .cargo/config.toml, which the build needs
export CARGO_NET_OFFLINE=true
%make_build %{make_opts}
%{cargo_license_summary}
%{cargo_license} > LICENSE.rust-deps
%cargo_vendor_manifest

%install
export CARGO_NET_OFFLINE=true
%make_install %{make_opts}

# Purge debian stuff
rm -rfv %{buildroot}/%{_datadir}/initramfs-tools

%post -n dkms-bcachefs
%dkms_post -m bcachefs -v %{kmodver}

%preun -n dkms-bcachefs
%dkms_preun -m bcachefs -v %{kmodver}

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

%files -n dkms-bcachefs
%license COPYING
%{_usrsrc}/bcachefs-%{kmodver}/

%changelog
%autochangelog
