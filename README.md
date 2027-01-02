# protonplus

[![Copr build status](https://copr.fedorainfracloud.org/coprs/wehagy/protonplus/package/protonplus/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/wehagy/protonplus/package/protonplus/)

Unofficial Fedora package for [ProtonPlus](https://github.com/Vysp3r/ProtonPlus), a manager of compatibility tools such as Proton, Wine, DXVK and VKD3D for Steam and other game launchers.

## Installation

```shell
sudo dnf copr enable wehagy/protonplus
sudo dnf install protonplus
```

`protonplus-next` is now `protonplus`: the next system update replaces it.

> [!NOTE]
> Packages are still published on Copr, now with builds managed by [Packit](https://packit.dev).\
> This repository no longer creates tags or releases. The existing ones are kept as history.

## Supported architectures

| Architecture | Supported |
|---|:-:|
| `x86_64` | ✅ |
| `aarch64` | ✅ |

## Reporting issues

- Packaging: [this repository](https://github.com/wehagy/rpm-protonplus/issues)
- Anything else: [upstream](https://github.com/Vysp3r/ProtonPlus/issues)

<!-- test report proof -->
