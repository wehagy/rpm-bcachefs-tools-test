SPEC := bcachefs-tools.spec
OUTDIR := $(CURDIR)/output
MOCK_CHROOT ?= fedora-$(shell rpm --eval '%{fedora}')-$(shell rpm --eval '%{_arch}')

.PHONY: srpm rpm

# Needs: rpmdevtools mock mock-rpmautospec
srpm:
	spectool -g $(SPEC)
	mock --root $(MOCK_CHROOT) --enable-plugin rpmautospec --buildsrpm \
		--spec $(SPEC) --sources $(CURDIR) --resultdir $(OUTDIR)/srpm

rpm: srpm
	mock --root $(MOCK_CHROOT) --rebuild $(OUTDIR)/srpm/*.src.rpm \
		--resultdir $(OUTDIR)/rpm
