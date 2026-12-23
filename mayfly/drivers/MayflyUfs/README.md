# Mayfly UFS bring-up work

This folder is the start of the mayfly SM8475 UFS port. The only code here so
far is the SMMU stream/context planning helper and a host-side model test. It
does not contain an XNU `IOService`, issue UFS commands, publish block media or
build an archive. The board config keeps `CONFIG_XNU_NATIVE_UFS=n`.

`SmmuTakeover.h` is adapted from [PongUfs at commit
`3c7e354504c241888316ab626a064bca011e4d38`](https://github.com/Chengdong-Yu/pong-ufs/tree/3c7e354504c241888316ab626a064bca011e4d38),
under the repository's BSD-2-Clause-Patent license. The board values used in
the test come from the same-model HakiOS findings: host `0x1d84000`, stream
`0xe0`, and 75 live context banks (with context bank 74 as the last one). They
are hypotheses for this phone until its live FDT and register reads agree.

The host test covers fourteen modeled cases: a new mapping, migration and reuse
of an exact firmware mapping, rejection of masked, duplicate and non-translation
stream mappings, avoiding an occupied context bank, hardware and board
capability bounds, DMA width boundaries, table exhaustion and MMIO readback failures.
Run the same entry point on Windows, macOS or Linux:

```sh
python mayfly/drivers/MayflyUfs/tests/run_host_test.py
```

The runner uses the Visual Studio C++ compiler on Windows when one is
installed; on other hosts it uses `CXX`, `clang++`, `g++` or `c++`. Build output
is written under the ignored `out/mayfly-ufs-host/` directory.

A passing host model checks planner decisions and write/readback behavior only.
It does not show that the phone's SMMU accepts the writes, that the UFS link
responds, or that iOS can mount a root volume.
