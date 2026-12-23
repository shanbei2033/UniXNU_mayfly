# mayfly device work

This directory is the first Xiaomi 12S board bring-up for UniXNU. Read the
project `docs/zh/porting/steps.md`, `docs/zh/porting/bring-up.md`, and
`移植方案.md` before changing the board.

The board uses SM8475 common resources and the iPhone17,1 iOS 26.6.2 profile.
Hardware values in `dts/mayfly.dts` come from the same-model HakiOS live
FDT/iomem dump, but stay provisional until the actual phone's FDT is read.
Do not flash an image while those values are provisional; the first test is
`fastboot boot`.

Use python mayfly/tools/collect_device_inputs.py while the phone is running
Android to collect a read-only inventory. It writes under ignored out/ and
never invokes su or writes a partition. Keep the iOS 26 runtime free of an
iOS 27 GPU add-on until an iOS 26 build is verified. Do not select ShengUfs:
its controller and stream defaults target SM8550, not mayfly's SM8475.

`dts/mayfly.dts` now exports provisional UFS, UFS PHY and Apps-SMMU nodes for
the XNU device tree. `drivers/MayflyUfs/SmmuTakeover.h` and its host test are
planning/reference code only; no UFS service or archive is linked yet. Keep
`CONFIG_XNU_NATIVE_UFS=n` until the storage front-end, root layout, iOS 26 ABI
and host tests are integrated. Do not describe a host model as a phone result.

The repository's `macos.yml` GitHub Actions workflow can build an in-tree board
with `device_path=mayfly`. It keeps only sanitized text logs for seven days and
does not upload IPSW members or images.
