# protonplus

[![Copr build status](https://copr.fedorainfracloud.org/coprs/wehagy/protonplus/package/protonplus/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/wehagy/protonplus/package/protonplus/)

Unofficial Fedora package for [ProtonPlus](https://github.com/Vysp3r/ProtonPlus), a manager of compatibility tools such as Proton, Wine, DXVK and VKD3D for Steam and other game launchers.

## Installation

```shell
sudo dnf copr enable wehagy/protonplus
sudo dnf install protonplus
```

`protonplus-next` no longer exists: the next system update replaces it with `protonplus`.

Fedora on `x86_64` and `aarch64`. RHEL and CentOS Stream are not supported.

## Reporting issues

- Packaging: [this repository](https://github.com/wehagy/rpm-protonplus/issues)
- Anything else: [upstream](https://github.com/Vysp3r/ProtonPlus/issues)
