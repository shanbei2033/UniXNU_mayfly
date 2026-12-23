# UniXNU mayfly

这是小米 12S（mayfly）的 UniXNU 适配分支，目标是让这台手机运行 iOS 26.6.2（23G90）。仓库保存板级配置、内核构建输入、UEFI 板级文件和移植记录。

本分支只做 iOS 26，不做 iPadOS 26。

## 项目简介

mayfly 使用 Qualcomm SM8475 芯片。适配工作以同型号 HakiOS 项目、SM8475 设备分支和 UniXNU 的 iOS 26 构建流程为参考，最终以目标手机的实际数据为准。

仓库不包含 Apple 系统镜像、厂商固件、手机分区镜像或编译产物。

## 当前状态

| 部分 | 状态 | 说明 |
| --- | --- | --- |
| 板级配置 | 已完成 | mayfly 目录、SM8475 配置、设备树草稿和 iOS 26.6.2 配置已经加入。 |
| 内核输入 | 已完成 | 23G90 的 Apple 内核集合已审计，95 个 XNU 补丁可以通过预检查。 |
| 内核编译 | 未验证 | Windows 主机没有 Xcode；GitHub Actions 还没有登记这个 fork 的工作流，因此没有真实云端编译结果。 |
| UEFI | 进行中 | 已加入同型号 mayfly 的 Mu-Silicium 板级覆盖文件，但它不是完整 UEFI，也还没有编译出 FD。 |
| UFS 和系统根卷 | 未开始 | UFS 服务、系统根卷、Data 卷和签名根策略尚未接入；当前配置没有启用 UFS。 |
| 真机测试 | 未开始 | 目前没有可启动镜像，也没有 mayfly 手机的启动日志。 |

因此，当前不能把配置检查、主机测试或同型号资料当成手机已经启动。

## 目录

- `mayfly/board.toml`：设备构建入口。
- `mayfly/dts/mayfly.dts`：当前设备树草稿，部分数值来自同型号 HakiOS，等待目标手机核对。
- `mayfly/configs/mayfly_ios26_defconfig`：iOS 26 内核配置。
- `profiles/os/ios-26.6.2-23G90-iphone17_1/`：目标 iOS 版本和 Apple 内核集合配置。
- `mayfly/uefi/overlay/`：mayfly 的 Mu-Silicium 板级覆盖文件，不是完整 UEFI 仓库。
- `mayfly/drivers/MayflyUfs/`：UFS 适配前的 SMMU 规划代码和主机测试，目前没有接进内核。
- `mayfly/移植方案.md`：完整方案、硬件来源和阶段记录。
- `mayfly/真机试验交接清单.md`：制作第一份真机测试包前的检查项。

## 构建与检查

在仓库根目录运行：

```sh
python unixnu defconfig mayfly_ios26_defconfig -D mayfly
python unixnu status --json -D mayfly
python scripts/porting-record.py check --device mayfly
python -m unittest discover -s scripts/unixnu -p 'test_*.py' -v
```

内核编译使用 GitHub Actions 的 macOS runner。启用 fork 的 Actions 后，手动运行 `macOS build`，选择：

- `device_path=mayfly`
- `defconfig=mayfly_ios26_defconfig`
- `steps=kernel`
- `xcode=26.6`
- `skip_prelink=true`（第一次只检查源码能否编译和链接；这个结果不能启动）

去掉 `skip_prelink` 后，才是带 Apple 内核集合预链接的内核构建。工作流当前只上传脱敏日志，不上传内核、启动镜像或 IPSW。

## 真机测试

第一次交付给手机测试前，必须先生成并验证三样东西：完成预链接的内核、包含 UniXNU 和 DarwinBoot 的 UEFI FD、以及通过 `boot.json` 校验的 Android boot header v4 启动镜像。当前这三样都还没有生成。

第一份测试镜像只验证原厂启动程序、BootShim、UEFI、UniXNU、DarwinBoot 到 XNU 入口的链路。由于 UFS 还没有接入，它不能承诺进入 iOS 桌面。

拿到手机后，先在 Android 下运行只读采集：

```powershell
python mayfly/tools/collect_device_inputs.py
```

核对设备树、内存和分区后，第一次只使用：

```powershell
fastboot devices
fastboot getvar product
fastboot boot boot.img
```

不使用 `fastboot flash`。

## 许可证

仓库代码使用 BSD-2-Clause-Patent。导入文件保留各自的许可证和版权信息；Apple 镜像、厂商固件和手机数据不提交到仓库。
