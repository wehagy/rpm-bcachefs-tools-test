# While there are no observable issues with LTO, Kent thinks it's bad,
# so disable for now until more testing can be done.
%global _lto_cflags %{nil}

# Userspace has no C sources left: debugsource would be empty, which rpm rejects
%undefine _debugsource_packages

# What DKMS registers the module as. Each package build needs its own: on an
# upgrade, the old package's %%preun runs after the new one's %%post.
%define kmodver %{version}-%{release}

%define make_opts VERSION="%{version}" DKMS_VERSION="%{kmodver}" BUILD_VERBOSE=1 PREFIX=%{_prefix} ROOT_SBINDIR=%{_sbindir}

Name:           bcachefs-tools
Version:        1.39.3
Release:        %autorelease
Summary:        Userspace tools for bcachefs

# --- rust ---
# Apache-2.0
# Apache-2.0 OR MIT
# Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
# MIT
# MIT OR Apache-2.0
# MPL-2.0
# Unlicense OR MIT
# --- misc ---
# GPL-2.0-only
# GPL-2.0-or-later
# LGPL-2.1-only
# BSD-3-Clause
License:        GPL-2.0-only AND GPL-2.0-or-later AND LGPL-2.1-only AND BSD-3-Clause AND (Apache-2.0 AND (Apache-2.0 OR MIT) AND (Apache-2.0 with LLVM-exception OR Apache-2.0 OR MIT) AND MIT AND MPL-2.0 AND (Unlicense OR MIT))
URL:            https://bcachefs.org/
Source0:        https://evilpiepirate.org/%{name}/%{name}-vendored-%{version}.tar.zst
Source1:        https://evilpiepirate.org/%{name}/%{name}-vendored-%{version}.tar.sign
Source2:        https://git.kernel.org/pub/scm/docs/kernel/pgpkeys.git/plain/keys/13AB336D8DCA6E76.asc

# Always build the kernel module locally, never download a prebuilt one
Patch0:         bcachefs-tools-no-prebuilt-dkms.patch

BuildRequires:  findutils
BuildRequires:  gcc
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

BuildRequires:  cargo-rpm-macros >= 25
BuildRequires:  cargo
BuildRequires:  rust
BuildRequires:  clang-devel
BuildRequires:  llvm-devel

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
Requires:       clang-devel
Requires:       diffutils
Requires:       dkms >= 3.2.1
Requires:       kernel-devel >= 6.16
Requires:       gcc
Requires:       make
Requires:       perl
Requires:       python3
Requires:       rust >= 1.89
Requires:       rust-src

Requires:       %{name} = %{version}-%{release}

BuildArch:      noarch

%description -n dkms-bcachefs
This package is an implementation of bcachefs built using DKMS to offer the kernel
module to mount, create, check, modify and correct any inconsistencies in the bcachefs
filesystem.

%preun -n dkms-bcachefs
if [ "$(dkms status -m bcachefs -v %{kmodver})" ]; then
   dkms remove -m bcachefs -v %{kmodver} --all || :
fi

%post -n dkms-bcachefs
if [ "$1" -ge "1" ]; then
   if [ -f /usr/lib/dkms/common.postinst ]; then
      /usr/lib/dkms/common.postinst bcachefs %{kmodver}
      exit $?
   fi
fi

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
%make_build %{make_opts}
%{cargo_license_summary}
%{cargo_license} > LICENSE.rust-deps
%cargo_vendor_manifest

%install
export CARGO_NET_OFFLINE=true
%make_install %{make_opts}

# Purge debian stuff
rm -rfv %{buildroot}/%{_datadir}/initramfs-tools

%changelog
%autochangelog
