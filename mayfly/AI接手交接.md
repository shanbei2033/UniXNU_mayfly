# mayfly 项目接手说明

这份文档给接手 mayfly 移植工作的 AI 使用。请从当前分支和工作树继续，不要重做已经通过的检查，也不要把主机模拟或配置检查说成手机启动。

## 项目目标

目标是让小米 12S（mayfly，SM8475）运行 iOS 26.6.2（23G90）。用户暂时没有手机，希望先把不依赖真机的开发推进到可以交给他运行 `fastboot boot` 的阶段。用户最终要求第一版能进入系统，不能把“到达 XNU 入口”当成完整目标。

当前至少要分清两个验收点：

1. **真机启动测试包**：内核、UEFI FD、payload 和 Android boot header v4 的 `boot.img` 均已在云端构建并通过文件校验，交给用户用 `fastboot boot`。第一包可先验证 ABL → BootShim → UEFI → UniXNU → DarwinBoot → XNU 的启动链。
2. **iOS 系统版**：XNU 能挂载 mayfly UFS 上的 iOS 根卷和 Data，并启动 `launchd`。目前 UFS 原生驱动、根卷、root policy 和 Data 路径都未完成；不能承诺第一包进入桌面。继续工作时要把这部分当成目标的一部分，不要因为启动链包做好就宣布整个移植完成。

真机测试前还必须对照目标机的 live FDT、内存图、UFS/SMMU 和 GPT。若用户仍没有手机，可先构建候选包并把同型号参考数据标为未核实；不能把同型号 HakiOS 数据写成目标机实测。

## 当前代码和远端状态

- 当前分支是 `codex/mayfly-actions-bringup`。最近两个提交是 `a3e25fe`（UEFI 和完整启动镜像工作流）及 `273aac4`（同步移植方案中的当前状态）。
- 已创建并推送 PR [#1](https://github.com/shanbei2033/UniXNU_mayfly/pull/1)，目标分支 `main`，目前为开放、可合并、非草稿状态；还没有 Actions 检查结果。接手前重新确认 PR 状态和 head commit，不要沿旧哈希操作。
- GitHub API 最近检查显示 Actions 权限为 enabled，但 `actions/workflows.total_count` 为 0，仓库没有 workflow run。工作流文件通过 actionlint，不是 YAML 语法错误。
- PR 尚未合并到 `main`。GitHub 需要在默认分支登记 workflow 后，才可能通过 `workflow_dispatch` 启动任务。需要先确认仓库 Actions 页面是否出现 `macOS build`；如果仍为空，处理 fork workflow 登记/默认分支更新，再实际派发构建。没看到 run ID 和日志前，不要说云端构建成功。
- Mu-Silicium 固定提交是 `96d84defd36bc14748b9d5655cdb9aa9ac7e8035`。研究 checkout 在被 `.gitignore` 忽略的 `out/research/Mu-Silicium`，5 个实际构建子模块已初始化。
- 本地 Windows 没有 Xcode、EDK II 的 `llvm-lib` 和 `make`。真实尝试 `python unixnu build firmware --uefi out/research/Mu-Silicium --edk2 out/feeds/mu_basecore-8f10084c -D mayfly -j2` 在开始编译前报 `llvm-lib not found on PATH`。完整 UEFI 和 XNU 编译必须走 macOS Actions runner 或带完整 EDK II/Xcode 工具链的机器；用户不需要为此装 WSL。
- 公开 `Project-Silicium/Device-Binaries` 没有 `mayfly` 目录。不要拿 `vili`、`nabu`、`willow` 等设备的三份同名 RAW 配置冒充 mayfly 输入。

## 已完成并有证据的工作

- mayfly DSC/FDF 已接入 UniXNU、UniXNURamDiskDxe、DarwinBoot 和压缩 ramdisk 解压支持。BootShim 与 SEC 补丁位于 `mayfly/uefi/patches/`，固定 Mu-Silicium checkout 上的 `git apply --check`、应用和反向应用均通过；应用后退出时研究 checkout 的 `git status --short` 与应用前一致。
- BootShim 已处理“FD 已在目标地址”和“需要先复制 FD”两种路径；payload 上限为 128 MiB，board payload 限 120 MiB；带 `UNXNFAT1` 的 payload 会搬到参考地址并发布 mailbox，复制数据和 mailbox 均清理数据缓存。对应源文件是 `mayfly/uefi/patches/0001-mayfly-bootshim-payload-mailbox.patch`。
- Mu-Silicium overlay 由 `scripts/prepare-mayfly-uefi.py` 安装。它固定上游提交、拒绝覆盖未知修改、支持旧 overlay manifest 迁移和重复更新。默认 mayfly 构建走 `MAYFLY_BLOB_FREE=1`：三份 RAW 只作为 FDF freeform，当前已接入的 DXE/APRIORI/C 代码没有读取它们，因此首包不依赖这些厂商文件；非 blob-free 构建仍能用 `--require-vendor-raw` 严格检查。
- Boot image 走 Android header v4。`scripts/unixnu/test_bootimg_embedded.py` 验证嵌入式 payload 的 ARM64 `image_size`、空 Android ramdisk 槽和 gzip/DTB round-trip；`scripts/stage-verified-bootimg.py` 只在 `boot.json` 报告 header v4、镜像哈希/大小吻合且 `hardware_tested=false` 时暂存 artifact。
- UFS SMMU planner 的 MSVC 主机模型有 14 个场景，通过只表示规划逻辑正确，不表示真实 UFS 或 SMMU 已工作。
- Actions 已加入可选 firmware 构建和 `kernel firmware payload bootimg` 组合。完整组合会构建 kernel、Mu-Silicium FD、payload 和 boot.img；boot.img 上传默认关闭。上传时因镜像包含唯一芯片 ID，使用 `UNIXNU_BOOTIMG_ARTIFACT_KEY` 加密后上传。
- 最近完成的验证：`python -m unittest discover -s scripts/unixnu -p 'test_*.py' -q` 为 54 项通过、1 项因缺 LZFSE 工具跳过；`python mayfly/drivers/MayflyUfs/tests/run_host_test.py` 为 14 场景通过；`python unixnu status --json -D mayfly` 通过；`python scripts/porting-record.py check --device mayfly` 为 14 个 area 通过；Actionlint 与 `git diff --check` 通过。

## 当前未完成项

- 当前没有 `kernel.macho`、UEFI FD、payload image、`boot.img` 或真机启动日志。所有本地文件 round-trip 测试都不是实际 Android ABL 或手机测试。
- Actions 工作流还没有登记、也没有任何真实 run。第一件事是让 workflow 可派发，然后分别跑云端 kernel 和 firmware；如果失败，以真实日志定位并修复，不能将本地检查代替。
- 目标手机的唯一芯片 ID 是 payload 必需输入：`board.toml` 将其设为 required，workflow 在组合构建前检查 Actions secret `UNIXNU_UNIQUE_CHIP_ID`。当前用户没有提供此值，Android 只读采集脚本也不收集它。不要编造、复用别人设备值或把它写入仓库。
- 目标手机 live FDT、真实内存保留区、设备 SKU、UFS/GPT 信息都未核实。`mayfly/dts/mayfly.dts` 和 `bootimg.dtb_node` 仍有同型号参考数据。
- `CONFIG_XNU_NATIVE_UFS=n`；没有 mayfly XNU UFS host/controller service、block media 发布、APFS root、Data seed/root policy 的完整集成。即便有第一份 `boot.img`，也可能只到 UEFI 菜单或 XNU 早期日志，不能进入桌面。
- KernelCache 对公开 XNU 的 prelink/ABI 差异尚未解决，AMFI 早期初始化地址没有确认。不能为了让链接通过而随意填猜测地址。

## 建议接手顺序

1. 先读本文件、`AGENTS.md`、`mayfly/移植方案.md`、`mayfly/真机试验交接清单.md`、`mayfly/porting.toml`，再看 PR #1 的最新 diff。不要重复做 README 或主机测试工作。
2. 在 GitHub Actions 页面检查 workflow 是否已登记。当前分支 PR 已 ready，但默认分支还没有本改动；如果 API 仍报 `total_count=0`，先解决默认分支 workflow 登记。不要只因 actionlint 通过就声称能运行。
3. workflow 登记后，先跑 `steps=firmware`、`device_path=mayfly`、`defconfig=mayfly_ios26_defconfig`、`xcode=26.6`、`skip_prelink=false`。默认不上传 FD。根据完整日志修复真实 DSC/FDF/EDK II 错误，直到生成且确认唯一 3 MiB mayfly FD。
4. 单独跑 `steps=kernel`。可以先用 `skip_prelink=true` 定位普通源码编译问题；这个输出不能启动。之后必须去掉 skip 让 23G90 KernelCache 预链接真实完成。逐项处理 ABI 或 AMFI 差异。
5. 用户提供目标手机唯一芯片 ID 后，让他在仓库 Actions Settings → Secrets 添加 `UNIXNU_UNIQUE_CHIP_ID`；如果要把含该值的 boot.img 从 Actions 下载，还设置一个强随机 `UNIXNU_BOOTIMG_ARTIFACT_KEY`。密钥不要写进仓库、日志或聊天。
6. 只有 workflow 登记、kernel prelink 和 firmware 都通过后，运行组合 `steps=kernel firmware payload bootimg`。`upload_bootimg` 默认 false；只有明确设置加密密钥且确实要交付 artifact 时才打开。Payload 要用真实 chip ID 生成 ADT；bootimg 阶段使用 workflow 生成的 `$WORK/device-tree/hardware.dtb`、`$WORK/payload/payload.img` 和 DEBUG FD。
7. 先核对 boot.json：header version 4、image_sha256 和镜像大小吻合、hardware_tested=false；再校验加密 artifact。镜像先标为候选包，等待第 8 步完成目标机数据核对后，再决定是否交给用户 fastboot boot；不能用暂定值包冒充已核实镜像。
8. 手机回到手边后，先在 Android 下运行 mayfly/tools/collect_device_inputs.py，检查 mayfly-live.dtb、iomem.txt、block-by-name.txt 和 userdata-bytes.txt；脚本不会读取完整 GPT 或 UNIXNU_UNIQUE_CHIP_ID，live FDT 失败时会明确生成 live-fdt-unavailable.txt。把采集结果和 bootloader 的 fastboot getvar product/current-slot 输出交回，核对后再交本次 fastboot boot 镜像；如果手机暂时不在手边，继续推进云端构建和可离线完成的 UFS/root 工作，不要把同型号参考数据当成实测。
9. 达到 XNU 后继续实现 UFS 根卷、root policy、Data seed 和 launchd；只有真实日志显示用户空间启动，才能说第一版进入 iOS 系统。用户最终目标没有完成前，不要把任务收窄到“UEFI 已能编译”或“XNU 已入口”。

## Actions 工作流注意事项

- 当前 .github/workflows/macos.yml 虽有 workflow_dispatch 配置，但 GitHub API 仍显示没有已登记 workflow，也没有 run。先检查默认分支是否包含工作流；只有 actionlint 通过不能证明工作流可派发。使用 gh pr view 1 和 gh run list 刷新状态。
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

- 其他设备的 Actions 记录曾出现 xcodebuild -version | head -n 1 让 Summary 步骤以 134 退出、但内核步骤实际成功的情况。若 run 只在 Summary 变红，先看具体构建步骤，再修工作流尾部，别误判为 mayfly 源码失败。

## 真机采集范围

mayfly/tools/collect_device_inputs.py 只读采集 Android 属性、meminfo、/proc/iomem、/dev/block/by-name 链接和 userdata 容量，并尝试读取 /sys/firmware/fdt。它不会提权、不会写分区，也不会采集完整 GPT 或 payload 所需的平台值。FDT 读不到时保留失败记录，不要把参考设备的数据补写成目标机实测。fastboot getvar product 和 current-slot 要在 bootloader 阶段另外运行。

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
