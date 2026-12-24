# UniXNU mayfly

本仓库用于将 UniXNU 适配到小米 12S（mayfly），目标系统为 iOS 26.6.2（23G90）。

## 项目状态

| 部分 | 状态 | 说明 |
| --- | --- | --- |
| 设备配置 | 已建立 | 已加入 mayfly 板级目录、SM8475 配置、设备树草稿和 iOS 26.6.2 配置，硬件数值等待真机核对。 |
| 内核编译 | 未验证 | iOS 26 内核输入和 95 个内核补丁已通过预检查，云端编译尚无结果。 |
| 启动固件 | 进行中 | 已加入 UEFI 启动固件的 mayfly 板级文件，尚未生成固件镜像。 |
| 存储与系统卷 | 尚未接入 | 手机存储（UFS）驱动、系统根卷和数据卷尚未接入。 |
| 真机测试 | 未开始 | 还没有 `boot.img` 或 mayfly 手机的启动日志。 |

## 目录结构

- `mayfly/board.toml`：设备构建入口。
- `mayfly/dts/mayfly.dts`：mayfly 设备树草稿。
- `mayfly/configs/mayfly_ios26_defconfig`：iOS 26 内核配置。
- `profiles/os/ios-26.6.2-23G90-iphone17_1/`：目标系统版本和 Apple 内核配置。
- `mayfly/uefi/overlay/`：用于 Mu-Silicium 固件源码树的 mayfly 板级文件。
- `mayfly/drivers/MayflyUfs/`：UFS 适配规划代码与主机测试。

## 构建与检查

在仓库根目录运行：

```sh
python unixnu defconfig mayfly_ios26_defconfig -D mayfly
python unixnu status --json -D mayfly
python scripts/porting-record.py check --device mayfly
python -m unittest discover -s scripts/unixnu -p 'test_*.py' -v
```

mayfly 使用 `CONFIG_XNU_ARM64_16K_PAGES` 的 16 KiB 内核页配置；可选的 `NativeMetal` 组件只在对应板级输入和系统版本完成核对后启用。

云端编译使用 [GitHub Actions](https://github.com/shanbei2033/UniXNU_mayfly/actions) 的 `macOS build` 任务。任务已登记，菜单级 UEFI 测试使用 `codex/mayfly-menu-bootimg` 分支和 `steps=firmware menu`；完整内核构建填写以下参数：

```text
device_path=mayfly
defconfig=mayfly_ios26_defconfig
steps=kernel
xcode=26.6
skip_prelink=true
```

先将 `skip_prelink` 设为 `true`，检查内核能否编译和链接；检查通过后改为 `false`，生成启动所需的内核。
UEFI 检查使用 `steps=firmware`，并设置 `device_path=mayfly`。工作流固定使用 Mu-Silicium 提交 `96d84defd36bc14748b9d5655cdb9aa9ac7e8035`。
单独下载 UEFI 固件时，启用 `upload_firmware_fd=true`；默认不会上传。
完整构建使用以下参数：

```text
device_path=mayfly
defconfig=mayfly_ios26_defconfig
steps=kernel firmware payload bootimg
xcode=26.6
```

载荷需要 Actions secret `UNIXNU_UNIQUE_CHIP_ID`。如果还要下载 `boot.img`，设置一个强随机值作为 Actions secret `UNIXNU_BOOTIMG_ARTIFACT_KEY`，并启用 `upload_bootimg=true`。镜像包含手机唯一芯片 ID，因此工作流只上传加密文件。下载附件后，先核对加密文件，再用同一个密钥解密：

```powershell
$env:UNIXNU_BOOTIMG_ARTIFACT_KEY = "<与 Actions secret 相同的值>"
shasum -a 256 -c mayfly-boot.img.enc.sha256
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in mayfly-boot.img.enc -out boot.img -pass env:UNIXNU_BOOTIMG_ARTIFACT_KEY
```

首份镜像目前用于验证启动链到 XNU；系统根卷和 UFS 适配完成前不能进入 iOS 桌面。

## 真机测试

交给手机测试前，需要先生成三项输出：完成预链接的内核、包含 UniXNU 和 DarwinBoot 的 UEFI 固件镜像，以及 Android boot header v4 格式的 `boot.img`。

首次测试验证 BootShim → UEFI → UniXNU → DarwinBoot → XNU 的启动流程。进入 iOS 桌面的测试安排在存储驱动和系统卷接入之后。

拿到手机后，先在 Android 下采集设备信息：

```powershell
python mayfly/tools/collect_device_inputs.py
```

核对设备树、内存和分区后，用 `fastboot boot` 从内存临时启动镜像：

```powershell
fastboot devices
fastboot getvar product
fastboot boot boot.img
```

## 相关资料

- [移植方案](mayfly/移植方案.md)
- [HakiOS 对照记录](mayfly/HakiOS对照.md)
- [真机试验交接清单](mayfly/真机试验交接清单.md)
- [mayfly UEFI 板级文件说明](mayfly/uefi/README.md)
- [UniXNU 设备移植步骤](docs/zh/porting/steps.md)
- [HakiOS mayfly](https://github.com/cotunjr/hakios-mayfly)

## 许可证

仓库代码使用 [BSD-2-Clause-Patent](LICENSE) 许可证。导入文件保留各自的许可证和版权信息。
