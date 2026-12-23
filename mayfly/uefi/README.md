# mayfly 的 UEFI 板级文件

这里放的是 HakiOS mayfly 项目公开的 Mu-Silicium 板级源码和配置，来源是：

- https://github.com/cotunjr/hakios-mayfly
- commit `de73cdbe5dba410ed198456c6737bf383f900eaa`

这些文件包括 `mayflyPkg` 的 DSC/FDF、SM8475 内存图、配置映射和 3 MiB UEFI FD 参数。它们只是给 Mu-Silicium 完整源码树使用的覆盖层，不是一个完整的 UEFI 仓库。

仓库不放厂商 UEFI 驱动、`uefi.elf`、编译出来的 FD，也不放 HakiOS 提取的二进制设备树。真正打包时，设备树由 `mayfly/dts/mayfly.dts` 在构建机上编译。

HakiOS 的 `mu-silicium-worktree.diff` 里有它自己的 `XnuLoader` 接线，不能直接套到 UniXNU。UniXNU 还要把现有 `DarwinBoot` 和 `UniXNUPkg` 接进 Mu-Silicium。

## 使用方法

1. 准备固定提交 `96d84defd36bc14748b9d5655cdb9aa9ac7e8035` 的 Mu-Silicium 完整源码树。
2. 在仓库根目录运行 `python scripts/prepare-mayfly-uefi.py --uefi PATH_TO_MU_SILICIUM`，由脚本复制 overlay 并检查本地改动和子模块。首个 blob-free 包不依赖厂商 RAW；只有非 blob-free 构建才加上 `--require-vendor-raw`。
3. 让 `mayfly/board.toml` 的固件构建使用这棵源码树；构建流程会临时应用 BootShim/SEC 补丁并在结束后回滚。
4. 在 macOS 云机器上编译 UEFI，再运行 `unixnu bootimg` 打包 `fastboot boot` 用的镜像。

目前还没有可下载的 mayfly UEFI FD；云端编译完成前，不把这一步说成已经完成。
