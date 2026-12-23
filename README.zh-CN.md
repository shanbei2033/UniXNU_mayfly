# UniXNU-mayfly

这是 UniXNU 的小米 12S（mayfly）适配分支。目标只有一个：让 mayfly 的 SM8475 硬件启动 iOS 26，当前选定的系统版本是 iOS 26.6.2（23G90）。这里放的是板级配置、内核适配和开发记录，不是通用的 UniXNU 主仓库说明。

## 现在做到哪了

当前还没有能在手机上开机的 iOS 镜像，也没有实机启动结果。

已经放进仓库的内容：

- `mayfly/` 板级目录，包含 SM8475 配置、mayfly 设备树、iOS 26 defconfig 和移植记录；
- iPhone17,1 / iOS 26.6.2 的 OS profile、KernelCache 检查记录和 XNU 补丁序列；
- 从同型号 HakiOS 记录整理出的 UFS、Apps-SMMU 和内存线索；
- `drivers/MayflyUfs/` 里的 SMMU 规划代码和主机模拟测试。它还不是完整的 UFS 驱动，当前没有接进内核；
- `.github/workflows/macos.yml` 的 mayfly 云端内核编译入口。

还没完成的关键部分：

- 目标手机的实时设备树、内存保留区和分区表；
- mayfly 专用 UEFI / DarwinBoot 接线；
- UFS 控制器、根卷和 Data 卷；
- 屏幕、触控、Adreno 730、无线和音频；
- 第一次 `fastboot boot`，以及进入 iOS 用户空间的实机日志。

这条分支只适配 iOS 26，不做 iPadOS 26 适配。手机到手前可以继续做配置、源码检查、主机测试和云端内核编译；需要真实 FDT、内存或 GPT 时再接手机。

## 目录怎么分

- `mayfly/移植方案.md`：完整开发方案、硬件来源、阶段目标和流量说明；
- `mayfly/HakiOS对照.md`：同型号 HakiOS 方案的逐项对照；
- `mayfly/board.toml`：板级配置入口；
- `mayfly/dts/mayfly.dts`：当前的暂定设备树；
- `mayfly/configs/mayfly_ios26_defconfig`：iOS 26 内核配置；
- `profiles/os/ios-26.6.2-23G90-iphone17_1/`：目标 iOS 26 profile；
- `mayfly/tools/collect_device_inputs.py`：手机连着 Android 时使用的只读采集工具，输出写入被忽略的 `out/`。

## 当前能跑的检查

在仓库根目录执行：

```sh
python unixnu defconfig mayfly_ios26_defconfig -D mayfly
python unixnu status --json -D mayfly
python scripts/porting-record.py check --device mayfly
python -m unittest scripts.unixnu.test_devicetree -v
```

Windows 本机没有 Xcode 和 XNU 编译工具，所以内核编译放在 GitHub Actions 的 macOS runner 上。手动运行 `macOS build` 时选择：

- `device_path=mayfly`
- `defconfig=mayfly_ios26_defconfig`
- `steps=kernel`
- 第一次只检查源码能否编译时，设置 `skip_prelink=true`。这只生成未预链接的原生内核，不能启动。
- `xcode=26.6`

当前工作流只上传脱敏文字日志，不上传 IPSW、内核或镜像。完整的云端流程和流量估算写在 [`mayfly/移植方案.md`](mayfly/%E7%A7%BB%E6%A4%8D%E6%96%B9%E6%A1%88.md)。

## 许可证

仓库代码遵循 BSD-2-Clause-Patent，详见 [`LICENSE`](LICENSE)。Apple 系统镜像、手机厂商固件和其他私有二进制不放进仓库。
