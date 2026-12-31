# bcachefs-tools

[![Copr build status](https://copr.fedorainfracloud.org/coprs/wehagy/bcachefs/package/bcachefs-tools/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/wehagy/bcachefs/package/bcachefs-tools/)

Unofficial [bcachefs-tools](https://github.com/koverstreet/bcachefs-tools) `rpm` package for Fedora, with the kernel module as DKMS (`dkms-bcachefs`).[^1]

DKMS compiles the module on your machine, during installation and again for each new kernel.

> [!WARNING]
> The module may not build for a new kernel, and `dnf` will not fail when that happens.\
> Before rebooting into a new kernel, check that `dkms status` shows it as `installed`. If not, keep using the previous one.

## Installation

1. Update the system, so that the kernel matches the latest `kernel-devel`:

   ```shell
   sudo dnf upgrade --refresh
   ```

2. Install the packages:

   ```shell
   sudo dnf copr enable wehagy/bcachefs
   sudo dnf install bcachefs-tools dkms-bcachefs
   ```

3. With Secure Boot enabled, enroll the DKMS key, or the module will not load:

   ```shell
   sudo mokutil --import /var/lib/dkms/mok.pub
   ```

   Choose a password. On the next boot, select "Enroll MOK" on the screen that appears and type the password. Only needed once.

4. Reboot.

## Supported architectures

| Architecture | Packages | Kernel module | Notes |
|---|:-:|:-:|---|
| `x86_64` | ✅ | ✅ | |
| `aarch64` | ✅ | ✅ | |
| `ppc64le` | ✅ | ⚠️ | Module not tested |
| `s390x` | ❌ | ❌ | The `io-uring` crate does not support it |
| `i686`, `armv7hl` | ❌ | ❌ | The Rust code does not build on 32-bit |

## Reporting issues

- Packaging: [this repository](https://github.com/wehagy/rpm-bcachefs-tools/issues)
- Anything else: [upstream](https://github.com/koverstreet/bcachefs-tools/issues)

[^1]: Based on the [Fedora](https://src.fedoraproject.org/rpms/bcachefs-tools) and [upstream](https://github.com/koverstreet/bcachefs-tools/blob/master/bcachefs-tools.spec) packages. Thanks to [@Conan-Kudo](https://github.com/Conan-Kudo), [@koverstreet](https://github.com/koverstreet) and all the contributors.
