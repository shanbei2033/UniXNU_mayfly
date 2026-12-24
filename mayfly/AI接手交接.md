# mayfly 项目接手说明

这份文档给接手 mayfly 移植工作的 AI 使用。请从当前分支和工作树继续，不要重做已经通过的检查，也不要把主机模拟或配置检查说成手机启动。

## 项目目标

目标是让小米 12S（mayfly，SM8475）运行 iOS 26.6.2（23G90）。用户暂时没有手机，希望先把不依赖真机的开发推进到可以交给他运行 `fastboot boot` 的阶段。用户最终要求第一版能进入系统，不能把“到达 XNU 入口”当成完整目标。

当前至少要分清两个验收点：

1. **真机启动测试包**：内核、UEFI FD、payload 和 Android boot header v4 的 `boot.img` 均已在云端构建并通过文件校验，交给用户用 `fastboot boot`。第一包可先验证 ABL → BootShim → UEFI → UniXNU → DarwinBoot → XNU 的启动链。
2. **iOS 系统版**：XNU 能挂载 mayfly UFS 上的 iOS 根卷和 Data，并启动 `launchd`。目前 UFS 原生驱动、根卷、root policy 和 Data 路径都未完成；不能承诺第一包进入桌面。继续工作时要把这部分当成目标的一部分，不要因为启动链包做好就宣布整个移植完成。

真机测试前还必须对照目标机的 live FDT、内存图、UFS/SMMU 和 GPT。若用户仍没有手机，可先构建候选包并把同型号参考数据标为未核实；不能把同型号 HakiOS 数据写成目标机实测。

## 当前代码和远端状态

- PR #1–#4 均已合入 `main`，当前 head 为 `83aea9a`；工作树干净。LZMA 回退、menu-only workflow、相关测试隔离和交接文档更新均已推送。
- 真实 macOS run `51506017384` 已通过 15 个 BootTemplate 测试和 `scripts/unixnu` 核心套件；run `51518682487` 也证明菜单相关核心测试通过，随后因无关的 `tests/macos/test_music_sidecar.py` 浏览器登录测试超时而失败。之后为 `firmware menu` 跳过无关应用套件的修改已合入 `main`。
- run `51522108097` 使用新 workflow 但仍在 hosted macOS arm64 队列等待，尚未生成 UEFI FD、menu `boot.img` 或完整 kernel。
- 用户已刷入 TWRP/取得 Magisk root；当前连接的是 MIUI 13 Android 12，具体为 `V13.0.6.0.SLTCNXM`，不再是之前的 Android 16 系统。
- 已完成目标机 root 只读采集：live FDT 891874 字节，SHA-256 `87fb55e610084f0dc13033c6ebee815c6a9c22958aa168a5694f902d958995d6`；userdata 容量 `240511856640` 字节；root `/proc/iomem` 已保存。
- Mu-Silicium 固定提交是 `96d84defd36bc14748b9d5655cdb9aa9ac7e8035`。研究 checkout 在被 `.gitignore` 忽略的 `out/research/Mu-Silicium`，5 个实际构建子模块已初始化。
- 本地 Windows 没有 Xcode、EDK II 的 `llvm-lib` 和 `make`。真实尝试 `python unixnu build firmware --uefi out/research/Mu-Silicium --edk2 out/feeds/mu_basecore-8f10084c -D mayfly -j2` 在开始编译前报 `llvm-lib not found on PATH`。完整 UEFI 和 XNU 编译必须走 macOS Actions runner 或带完整 EDK II/Xcode 工具链的机器；用户不需要为此装 WSL。
- 公开 `Project-Silicium/Device-Binaries` 没有 `mayfly` 目录。不要拿 `vili`、`nabu`、`willow` 等设备的三份同名 RAW 配置冒充 mayfly 输入。

## 已完成并有证据的工作

- mayfly DSC/FDF 已接入 UniXNU、UniXNURamDiskDxe、DarwinBoot 和压缩 ramdisk 解压支持。BootShim 与 SEC 补丁位于 `mayfly/uefi/patches/`，固定 Mu-Silicium checkout 上的 `git apply --check`、应用和反向应用均通过；应用后退出时研究 checkout 的 `git status --short` 与应用前一致。
- BootShim 已处理“FD 已在目标地址”和“需要先复制 FD”两种路径；payload 上限为 128 MiB，board payload 限 120 MiB；带 `UNXNFAT1` 的 payload 会搬到参考地址并发布 mailbox，复制数据和 mailbox 均清理数据缓存。对应源文件是 `mayfly/uefi/patches/0001-mayfly-bootshim-payload-mailbox.patch`。
- Mu-Silicium overlay 由 `scripts/prepare-mayfly-uefi.py` 安装。它固定上游提交、拒绝覆盖未知修改、支持旧 overlay manifest 迁移和重复更新。默认 mayfly 构建走 `MAYFLY_BLOB_FREE=1`：三份 RAW 只作为 FDF freeform，当前已接入的 DXE/APRIORI/C 代码没有读取它们，因此首包不依赖这些厂商文件；非 blob-free 构建仍能用 `--require-vendor-raw` 严格检查。
- Boot image 走 Android header v4。`scripts/unixnu/test_bootimg_embedded.py` 验证嵌入式 payload 的 ARM64 `image_size`、空 Android ramdisk 槽和 gzip/DTB round-trip；`scripts/stage-verified-bootimg.py` 只在 `boot.json` 报告 header v4、镜像哈希/大小吻合且 `hardware_tested=false` 时暂存 artifact。
- UFS SMMU planner 的 MSVC 主机模型有 14 个场景，通过只表示规划逻辑正确，不表示真实 UFS 或 SMMU 已工作。
- Actions 支持 `firmware menu` 菜单测试镜像：无 payload、无需 `UNIXNU_UNIQUE_CHIP_ID`，只验收 ABL → BootShim → UEFI；`upload_menu_bootimg=true` 上传 7 天 artifact。含实际 payload 的 `boot.img` 仍需 `UNIXNU_BOOTIMG_ARTIFACT_KEY` 加密上传。
- 最近验证：Python 3.14 下 `scripts/unixnu` 59 项通过、1 项因缺 LZFSE 工具跳过；Python 3.15 下 BootTemplate 为 15 项通过；UFS planner 14 场景通过；`unixnu status --json -D mayfly` 和 `porting-record.py check --device mayfly` 通过。macOS Actions 首次失败原因已定位并修复，但当前分支还没有云端复跑结果。

## 当前未完成项

- 当前没有 `kernel.macho`、UEFI FD、menu `boot.img` 或真机启动日志；最新 menu run `51522108097` 仍未获得 runner。
- 目标机已经确认是 8 GB SKU：root `/proc/iomem` 的高端 RAM 为 `0x840000000-0x97fffffff`，不能继续使用 12 GB HakiOS 的 `0x840000000-0xa7fffffff` 参考范围。
- 目标机 live FDT 已成功采集，文件为 `out/mayfly-reference/20261224T073424Z/mayfly-live.dtb`，SHA-256 为 `87fb55e610084f0dc13033c6ebee815c6a9c22958aa168a5694f902d958995d6`。root `/proc/iomem`、userdata 容量和 block-by-name 资料同目录保存。
- 目标机 userdata 为 `240511856640` 字节（约 224 GiB），链接为 `/dev/block/sda36`；`boot_a/b` 为 `/dev/block/sde14/43`，`vendor_boot_a/b` 为 `/dev/block/sde25/54`，`recovery_a/b` 为 `/dev/block/sde28/56`，`super` 为 `/dev/block/sda28`。完整 GPT 起止 LBA 仍未读取。
- SoC 暴露 `/sys/devices/soc0/serial_number=0x0000043bb4d08429`，但没有证据证明它等于 `UNIXNU_UNIQUE_CHIP_ID`；不能直接用于 payload。
- `CONFIG_XNU_NATIVE_UFS=n`；没有 mayfly XNU UFS host/controller service、block media 发布、APFS root、Data seed/root policy 的完整集成。即便有第一份 `boot.img`，也可能只到 UEFI 菜单或 XNU 早期日志，不能进入桌面。
- KernelCache 对公开 XNU 的 prelink/ABI 差异尚未解决，AMFI 早期初始化地址没有确认。不能为了让链接通过而随意填猜测地址。

## 建议接手顺序

1. 先读本文件、`AGENTS.md`、`mayfly/移植方案.md`、`mayfly/真机试验交接清单.md`、`mayfly/porting.toml`，再查看 Actions run `51518682487`。PR #1–#3 均已合入。
2. 等 menu run `51522108097` 或后续重派任务获得 runner。参数为 `steps=firmware menu`、`device_path=mayfly`、`defconfig=mayfly_ios26_defconfig`、`xcode=26.6`、`upload_menu_bootimg=true`；它应编译 blob-free FD 和无 payload 的 header-v4 菜单包，不需要芯片种子。
3. 使用已采集的 8 GB 目标机 FDT/iomem 修正板级内存与保留区，再确认 menu run 的 firmware、DTB、bootimg、stage/upload 均通过；随后单独运行 `steps=kernel` 且 `skip_prelink=false`，读取 23G90 prelink ABI 报告。
4. 目标机 root 采集已完成；下一项硬件输入是只读 GPT 起止 LBA 和平台种子来源核实。在这两项确认前不要构建真实 payload。
5. 目标手机平台种子经来源确认后，再由用户放入 Actions secret `UNIXNU_UNIQUE_CHIP_ID`；若上传含该值的完整 boot.img，再设置 `UNIXNU_BOOTIMG_ARTIFACT_KEY`。密钥不要写进仓库、日志或聊天。
6. 只有 workflow 登记、kernel prelink 和 firmware 都通过后，运行组合 `steps=kernel firmware payload bootimg`。`upload_bootimg` 默认 false；只有明确设置加密密钥且确实要交付 artifact 时才打开。Payload 要用真实 chip ID 生成 ADT；bootimg 阶段使用 workflow 生成的 `$WORK/device-tree/hardware.dtb`、`$WORK/payload/payload.img` 和 DEBUG FD。
7. 先核对 boot.json：header version 4、image_sha256 和镜像大小吻合、hardware_tested=false；再校验加密 artifact。镜像先标为候选包，等待第 8 步完成目标机数据核对后，再决定是否交给用户 fastboot boot；不能用暂定值包冒充已核实镜像。
8. 手机回到手边后，先在 Android 下运行 mayfly/tools/collect_device_inputs.py，检查 mayfly-live.dtb、iomem.txt、block-by-name.txt 和 userdata-bytes.txt；脚本不会读取完整 GPT 或 UNIXNU_UNIQUE_CHIP_ID，live FDT 失败时会明确生成 live-fdt-unavailable.txt。把采集结果和 bootloader 的 fastboot getvar product/current-slot 输出交回，核对后再交本次 fastboot boot 镜像；如果手机暂时不在手边，继续推进云端构建和可离线完成的 UFS/root 工作，不要把同型号参考数据当成实测。
9. 达到 XNU 后继续实现 UFS 根卷、root policy、Data seed 和 launchd；只有真实日志显示用户空间启动，才能说第一版进入 iOS 系统。用户最终目标没有完成前，不要把任务收窄到“UEFI 已能编译”或“XNU 已入口”。

## Actions 工作流注意事项

- `macOS build` 已登记。LZMA 回退、两条跨平台回归测试和 Summary SIGPIPE 修复已合入；macOS Python 3.13 真实跑过 15 个 BootTemplate 测试及完整 `scripts/unixnu` suite。多个后续 job 在 15 分钟内没有取得 hosted macOS arm64 runner 后被取消，GitHub 注释明确指出容量限制。`Docs` 的 npm build 成功，Pages 部署仅因仓库没有启用 Pages 而失败。
- 独立 firmware 构建默认不上传 FD，runner 清理时会删掉临时 Mu-Silicium checkout。要单独取 FD，设置 upload_firmware_fd=true；完整组合构建会直接使用当次生成的 FD。
- 完整组合参数为 device_path=mayfly、defconfig=mayfly_ios26_defconfig、steps=kernel firmware payload bootimg、xcode=26.6、skip_prelink=false。kernel 的 skip_prelink=true 只适合排查普通源码构建，结果不可启动。
- payload 需要 Actions secret UNIXNU_UNIQUE_CHIP_ID。当前采集脚本没有读取这个值，现有资料没有验证如何从目标设备安全取得；接手者先查清来源，不能猜值或借用别的设备值。镜像下载另需 UNIXNU_BOOTIMG_ARTIFACT_KEY；这份密钥要作为 Actions secret 保存，也要在用户电脑另存同一份值才能解密。
- upload_bootimg 默认关闭。打开后工作流检查 boot.json，再将 boot.img 加密上传，artifact 保留 7 天。加密文件旁的 .sha256 是外层校验，boot.json 的 image_sha256 是解密后的镜像哈希。
- PowerShell 不一定有 shasum；检查和解密可用下面命令，随后把输出哈希与 boot.json 对照：

~~~powershell
$expected = (Get-Content .\mayfly-boot.img.enc.sha256 -Raw).Trim().Split()[0].ToLower()
$actual = (Get-FileHash .\mayfly-boot.img.enc -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expected) { throw 'encrypted artifact SHA-256 mismatch' }
$env:UNIXNU_BOOTIMG_ARTIFACT_KEY = '<本机保留的同一密钥>'
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in .\mayfly-boot.img.enc -out .\boot.img -pass env:UNIXNU_BOOTIMG_ARTIFACT_KEY
(Get-FileHash .\boot.img -Algorithm SHA256).Hash.ToLower()
Remove-Item Env:UNIXNU_BOOTIMG_ARTIFACT_KEY
~~~

- xcodebuild Summary 已在当前分支改为先写文件再读取，避免 `head` 提前关闭管道导致 SIGPIPE。

## 真机采集范围

mayfly/tools/collect_device_inputs.py 只读采集 Android 属性、meminfo、/proc/iomem、/dev/block/by-name 链接和 userdata 容量，并尝试读取 /sys/firmware/fdt。它不会提权、不会写分区，也不会采集完整 GPT 或 payload 所需的平台值。FDT 读不到时保留失败记录，不要把参考设备的数据补写成目标机实测。fastboot getvar product 和 current-slot 要在 bootloader 阶段另外运行。

### 当前目标机实测记录（2026-12-24）

用户已刷入 MIUI 13 并保留 Magisk root，当前设备通过 ADB 连接。已确认 `uid=0(root)`，未执行分区写入。当前系统属性：`mayfly`、`2206123SC`、Android 12、`V13.0.6.0.SLTCNXM`。

root 采集目录为 `out/mayfly-reference/20261224T073424Z/`，包括 `mayfly-live.dtb`、`iomem-root.txt`、`userdata-bytes-root.txt`、`block-by-name.txt`、`device-properties.txt` 和 `meminfo.txt`。FDT 文件为 891874 字节，SHA-256 为 `87fb55e610084f0dc13033c6ebee815c6a9c22958aa168a5694f902d958995d6`；userdata 为 `240511856640` 字节。

root `/proc/iomem` 显示目标机高端 RAM 为 `0x840000000-0x97fffffff`，这是当前 8 GB SKU 的实测范围；12 GB HakiOS 的 `0x840000000-0xa7fffffff` 只能保留为历史参考。目标机 UFS host `0x1d84000`、PHY `0x1d80000`、Apps-SMMU `0x15000000` 与现有 mayfly 参考一致。

用户最初使用 SourceForge 的 mayfly TWRP recovery 获取 root；当前不需要再次刷 recovery。后续只读采集可使用 `adb shell su -c`，禁止用 root 命令写分区。

## 交给用户的真机命令

先在 Android 中运行只读采集并把 `out/mayfly-reference/<时间戳>/` 发回。校对设备信息并交付镜像后，用户在 bootloader 执行：

```powershell
fastboot devices
fastboot getvar product
fastboot getvar current-slot
fastboot boot boot.img
```

第一次不使用 `fastboot flash`。日志要和本次 `boot.json`、镜像哈希一起保存。

## 本轮改动位置

- `mayfly/board.toml`、`mayfly/uefi/overlay/`、`mayfly/uefi/patches/`：板级 UEFI、blob-free 和 BootShim/SEC 接线。
- `scripts/prepare-mayfly-uefi.py`、`scripts/unixnu/firmware.py`：overlay 安装、冲突保护和固件构建时临时打补丁。
- `.github/workflows/macos.yml`：kernel、firmware、payload、bootimg 的云端入口及可选加密 artifact。
- `scripts/stage-verified-bootimg.py`、`scripts/unixnu/test_bootimg_embedded.py`、`scripts/unixnu/test_prepare_mayfly_uefi.py`、`scripts/unixnu/test_stage_verified_bootimg.py`：镜像校验和主机测试。
- `mayfly/移植方案.md`、`mayfly/真机试验交接清单.md`：当前进度和用户试机门槛。

本次 PR 还包含 UFS planner 的 Windows/MSVC 兼容修复和 14 场景扩展。测试结果只证明主机模型的行为。

## 本次交接结论

当前交接文档还没有真实云端构建或手机结果。它不代表任务完成，也不是停在文档工作的理由。接手后继续把工作流跑通、修复真实构建错误并推进 UFS/root/Data/launchd 路径；只有到达用户需要真机验证的具体节点，才把采集和 fastboot boot 步骤交给用户。最终目标仍是用真实日志证明 mayfly 进入 iOS 用户空间。
