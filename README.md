# bcachefs-tools

Unofficial [bcachefs-tools](https://github.com/koverstreet/bcachefs-tools) `rpm` package, with the kernel module as DKMS (`dkms-bcachefs`).\
Based on the [Fedora package](https://src.fedoraproject.org/rpms/bcachefs-tools) by Neal Gompa.

Unlike upstream's own spec file, the kernel module is always built on your machine: a prebuilt one is never downloaded.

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

```shell
sudo dnf copr enable --vendor-change=to-repo wehagy/bcachefs
sudo dnf install bcachefs-tools dkms-bcachefs
```

---

**⚠️  NOTE:** RHEL / CentOS Stream is not supported.
