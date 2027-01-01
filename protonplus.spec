%global app_id com.vysp3r.ProtonPlus

Name:           protonplus
Version:        0.6.9
Release:        %autorelease
Summary:        Manage compatibility tools for Linux game launchers
# The only ones upstream builds and tests
ExclusiveArch:  x86_64 aarch64

# ProtonPlus is GPL-3.0-or-later. Built into the program: the Font Awesome
# icons (CC-BY-4.0). Installed: the AppStream metadata (FSFAP).
License:        GPL-3.0-or-later AND CC-BY-4.0 AND FSFAP
URL:            https://protonplus.vysp3r.com
Source0:        https://github.com/Vysp3r/ProtonPlus/releases/download/v%{version}/ProtonPlus-%{version}-source.tar.gz
Source1:        https://github.com/Vysp3r/ProtonPlus/releases/download/v%{version}/SHA256SUMS

BuildRequires:  gcc
BuildRequires:  gettext
BuildRequires:  meson
BuildRequires:  vala

BuildRequires:  pkgconfig(cairo)
BuildRequires:  pkgconfig(gee-0.8)
BuildRequires:  pkgconfig(gio-unix-2.0)
BuildRequires:  pkgconfig(glib-2.0)
BuildRequires:  pkgconfig(gtk4)
BuildRequires:  pkgconfig(json-glib-1.0)
BuildRequires:  pkgconfig(libadwaita-1)
BuildRequires:  pkgconfig(libarchive)
BuildRequires:  pkgconfig(libsoup-3.0)
BuildRequires:  pkgconfig(sdl3)
BuildRequires:  pkgconfig(sqlite3)
BuildRequires:  pkgconfig(yaml-0.1)

# Tests
BuildRequires:  appstream
BuildRequires:  dbus-daemon
BuildRequires:  dejavu-sans-fonts
BuildRequires:  desktop-file-utils
BuildRequires:  git-core
BuildRequires:  glibc-langpack-en
BuildRequires:  make
BuildRequires:  xorg-x11-server-Xvfb
BuildRequires:  xorg-x11-xauth
BuildRequires:  /usr/bin/xmllint

Requires:       ca-certificates
# Saves the settings
Requires:       dconf
# HTTPS for libsoup
Requires:       glib-networking
Requires:       hicolor-icon-theme

# The testing package, until 0.6 became the stable version
Provides:       protonplus-next = %{version}-%{release}
Obsoletes:      protonplus-next < %{version}-%{release}

%description
ProtonPlus installs, updates and removes compatibility tools such as Proton,
Wine, DXVK and VKD3D for Steam and other Linux game launchers. It also selects
the tool and the launch options of each game.

%prep
# The list has every file of the release: check only the one present
(cd %{_sourcedir} && sha256sum --check --strict --ignore-missing SHA256SUMS)
%autosetup -n ProtonPlus-%{version}

%build
%meson
%meson_build

%install
%meson_install
%find_lang %{app_id}

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/%{app_id}.desktop
# Upstream tests; the interface ones need a session bus
dbus-run-session -- %{shrink:%meson_test}

%files -f %{app_id}.lang
%license LICENSE.md
%doc README.md
%{_bindir}/protonplus
%{_datadir}/applications/%{app_id}.desktop
%{_datadir}/glib-2.0/schemas/%{app_id}.gschema.xml
%{_datadir}/icons/hicolor/*/apps/%{app_id}.png
%{_metainfodir}/%{app_id}.metainfo.xml

%changelog
%autochangelog
