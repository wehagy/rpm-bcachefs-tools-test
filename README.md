# bcachefs-tools

Unofficial [bcachefs-tools](https://github.com/koverstreet/bcachefs-tools) `rpm` package, with the kernel module as DKMS (`dkms-bcachefs`).\
Based on the [Fedora package](https://src.fedoraproject.org/rpms/bcachefs-tools) by [@Conan-Kudo](https://github.com/Conan-Kudo) (Neal Gompa) and contributors.

The kernel module is always built on your machine, during the installation and after each kernel update, as usual with DKMS.\
Upstream's own package is different: it first tries to download a prebuilt module.

To report packaging bugs, please use the [downstream issue tracker](https://github.com/wehagy/rpm-bcachefs-tools/issues).\
For anything else, please refer to the [upstream issue tracker](https://github.com/koverstreet/bcachefs-tools/issues).

---

## 📊 Status

Copr project: [wehagy/bcachefs](https://copr.fedorainfracloud.org/coprs/wehagy/bcachefs)

| **Spec File** | **Copr Build Status** |
|---|---|
| [bcachefs-tools.spec](https://github.com/wehagy/rpm-bcachefs-tools/blob/main/bcachefs-tools.spec) | [![Copr build status](https://copr.fedorainfracloud.org/coprs/wehagy/bcachefs/package/bcachefs-tools/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/wehagy/bcachefs/package/bcachefs-tools/) |

---

## 📥 Installation Instructions

> [!IMPORTANT]
> With Secure Boot enabled, the kernel module only loads after you enroll the DKMS key.\
> After installing, run the command below and choose a password. Reboot, select "Enroll MOK" on the screen that appears and type the password. Only needed once.
>
> ```shell
> sudo mokutil --import /var/lib/dkms/mok.pub
> ```

Update the system and reboot first.

```shell
sudo dnf copr enable wehagy/bcachefs
sudo dnf install bcachefs-tools dkms-bcachefs
```

`dnf` does not fail when the module does not build. After each update, before rebooting, check that `dkms status` shows `installed` for the kernel you will boot.

---

> [!NOTE]
> The kernel module is tested on `x86_64` and `aarch64`. On `ppc64le` and `s390x` the packages are built, but the module is not tested.\
> RHEL / CentOS Stream is not supported.
