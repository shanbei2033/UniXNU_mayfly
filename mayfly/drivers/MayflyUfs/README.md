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

The host test covers six modeled cases: a fresh handoff, migration of one exact
firmware mapping, rejection of a masked stream, avoidance of an occupied bank,
DMA address-width refusal and stream-table exhaustion. Run it on macOS or Linux
with a C++17 compiler:

```sh
clang++ -std=c++17 -Wall -Wextra -Werror \
  mayfly/drivers/MayflyUfs/tests/SmmuTakeoverHost.cpp \
  -o /tmp/mayfly-ufs-smmu-host
/tmp/mayfly-ufs-smmu-host
```

A passing host model is only a check of the planner's decisions. It does not
show that the phone's SMMU accepts those writes, that the UFS link responds, or
that iOS can mount a root volume.
