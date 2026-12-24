# mayfly HakiOS 代码对照记录

检查时间：2026-12-23。这里记录的是对 cotunjr/hakios-mayfly 公开仓库、共享 XNU 分支和 mayfly UEFI 文件的核对结果。它能证明同一型号过去跑过 iOS 16.5，不能证明当前目标 iOS 26.6.2 已经可启动。

- mayfly 设备仓库固定提交：[de73cdbe5dba410ed198456c6737bf383f900eaa](https://github.com/cotunjr/hakios-mayfly/tree/de73cdbe5dba410ed198456c6737bf383f900eaa)。主 README 报告日期为 2026-11-01。
- 共用 XNU/loader 仓库固定提交：[9d3c291a9f9f4082d9571f9b2984d0026778a36b](https://github.com/cotunjr/hakios-xnu-kernel/tree/9d3c291a9f9f4082d9571f9b2984d0026778a36b)。它包含 UEFI loader、UFS 访问和同型号驱动。
- 同型号发现：[FINDINGS.md](https://github.com/cotunjr/hakios-mayfly/blob/de73cdbe5dba410ed198456c6737bf383f900eaa/docs/FINDINGS.md)、[启动历史](https://github.com/cotunjr/hakios-mayfly/blob/de73cdbe5dba410ed198456c6737bf383f900eaa/docs/HISTORY.md)、[未解决问题](https://github.com/cotunjr/hakios-mayfly/blob/de73cdbe5dba410ed198456c6737bf383f900eaa/docs/OPEN-ISSUES.md)。README 和日志只报告 iOS 16.5 / build 20F66。

## 真正跑通的是哪条启动链

HakiOS 的公开流程是 ABL 临时接收 fastboot boot 映像，然后启动 Mu-Silicium UEFI 和 HakiOS 自己的 xnuloader。UEFI 不加载 Qualcomm 厂商 DXE，继续使用 ABL 留下的 framebuffer。XNU、Darwin root 和用户态都属于 HakiOS 自己的 Darwin 22 / iOS 16 方案。

对 mayfly 复用价值最高的固件事实是：ABL 接收 Android boot header v4，OS version 和 patch level 写 0；payload 放在物理地址 0xB0000000。0xF0000000 位于该机 TrustZone apps carve-out，HakiOS 记录写入这里会导致复位。帧缓冲区在 0xB8000000，大小 0x02B00000，模式为 1080×2400、stride 4320。HakiOS 的 UEFI 包将 FD 放在 0xA7100000，大小 3 MiB；DXE heap 放在 0xC7000000，大小 0x18000000，并为 HYP、TZ、display 和 MTE carve-out 留空。

UniXNU 目前只在 mayfly 的 boot.toml 填了 FD 路径占位项，还没有接入 HakiOS 的 BootShim payload 搬运和 UEFI board package。UniXNU 的 ramdisk 代码依靠 Mu-Silicium FDT initrd 或 0xA70FF000 mailbox 发布 UNXNFAT1；因此还要核对 mayfly ABL 到底给哪种入口，并写一个明确的 BootShim/UEFI 改动。头字段设对不能替代这步验证。

## UFS：先分清 loader 和 XNU 两种实现

HakiOS 已启动 iOS 16 的方案由 loader 接手 UFS。ABL 保持 UFS host 开启，却清除 SID 0xE0 的 apps-SMMU 映射。HakiOS loader 给它分配可用的 stream-match entry 和 context bank 74，并设 stage-1 bypass；DMA list 放在 0xA9000000。LUN 0xD0 休眠时先发送 START STOP UNIT，然后读取 LUN 0 的 GPT，并把 userdata 区域作为 Darwin 磁盘提供给 XNU。它不是 UniXNU 当前的 DarwinBoot UEFI，也不是 XNU 内置的通用 block service，不能原样把 loader 的 C 代码复制到 UniXNU 驱动目录。

HakiOS 公共 XNU 树的 loader 还包含后来加入的 native UFS 可选分支；这和前面显示 iOS 16 桌面的 loader 服务不是同一条接口。要移用这段 native 驱动，得重新检查它的启动参数、驱动 ABI 和 root 文件布局，不能只因为同仓库有源码就说该路径实机成功。

更像 UniXNU XNU driver 的是 PongUfs，固定源码见 [README](https://github.com/Chengdong-Yu/pong-ufs/blob/3c7e354504c241888316ab626a064bca011e4d38/README.md)、[SM8475 UFS transport](https://github.com/Chengdong-Yu/pong-ufs/blob/3c7e354504c241888316ab626a064bca011e4d38/PongUfsTransport.cpp) 和 [SMMU 接管](https://github.com/Chengdong-Yu/pong-ufs/blob/3c7e354504c241888316ab626a064bca011e4d38/SmmuTakeover.h)。Pong 和 mayfly 是 SM8475，host 0x1D84000、SID 0xE0、UFS interrupt SPI 265 对得上。代码有 DMA 几何检查、暂停 host queue、审核 SMMU capability、设置或迁移 stream 后读回确认等逻辑。

但 PongUfs 不是直接插入就能工作的 mayfly 包：它要求 device tree 提供 pong 专用属性；root parser 只接受 Pong userdata GPT 区域和 SHNGROOT v1，默认需要 OS/SystemOS/Data 三个窗口；代码还 include 它的 PongProbe.h 并可能跟 Pong 其他组件锁定 SMMU ownership。mayfly 必须先量自己的 GPT、块大小和 SMMU 空槽；再决定使用 SHNGROOT、重新写 layout parser，或改为不同的 loader-block 协议。Data 持久化写入也要独立设计，不能拿 loader 当前只读能力或 root 的可写 flag 冒充完成。


mayfly DTS 目前已经把 UFS host 的三个寄存器区间、QMP-v4 PHY、Apps-SMMU 和 provisional SID 0xE0 导出给 XNU 的 ADT。Pong 侧的 SMMU 规划代码已放进 `mayfly/drivers/MayflyUfs/SmmuTakeover.h`，旁边有一份模拟 75 个 context bank / 113 个 match group 的主机测试。它先验证从硬件 ID 寄存器和板级范围取交集、处理已占 SID、拒绝 masked SID，并检查 DMA 地址范围。当前测试还没运行，驱动也未接入 XNU；这一步只是把寄存器策略拆出来，不能当成 UFS 已适配。

接下来要补的是 `IOService` 前端与 `IOBlockStorageDevice` 发布，且要删去 Pong 硬编码的 userdata 起止 LBA。还需要把块读取接到当前 iOS 26 的已签名 root policy，不直接使用 Pong 的 SHNGROOT manifest；否则只是得到一个可读块设备，仍不能证明 APFS 根卷和 Data 能安全启动。mayfly 根盘格式没有定下来前，保持 UFS 配置关闭。

## 内存、CPU 与板级外设

HakiOS 12 GB 设备实测的高 RAM 是从 0x840000000 起、大小 0x240000000，到 0xA7FFFFFFF 为止；这解释了本仓库 DTS 目前使用的 9 GiB 高端 bank。Mayfly 还有不同内存 SKU，必须用手上这台机器的 FDT/UEFI map 校验。HakiOS 给 UEFI heap 另留 384 MiB；UniXNU DTS 目前还没有完整表达 carve-out，不能照抄同型号的总 RAM 当作 XNU 可用 RAM。

Xiaomi 12S 共有 8 核。HakiOS 为 loader 保留 core 0，XNU 只用 cores 0–6（启动核配置另有说明），这不是 SoC 的核数。首轮可以先比照保守模式减少并行变量；后面要逐核确认 PAC、TGran16、GICR 访问和 PSCI，再决定是否让第八核上线。

可直接参考但仍需确认本机差异的外设信息：L3S 1080×2400 command-mode 面板、ABL framebuffer stride 4320、ST FTS 触控、SE4 GENI FIFO 可能被 TrustZone 禁用、Adreno 730 v3 ID 0x07030002、QCA6490 PCIe ID 17cb:1103 和 Wi-Fi SMMU SID 0x1C01。音频是 AudioReach/GPR 加两颗 AW88261；扬声器用 tertiary TDM，而不是 Pong 设备的功放参数。

## 目前还没解决的实机问题

HakiOS 记录的系统在高负载约 86–94°C 附近偶发重启；Wi-Fi QMI/PCIe 启动也有约一半失败的情况。内存压力下有应用冻结。以上原因在它的公开 issue 中仍未定论。首版应关 GPU 和网络等非必需负载，留一条可复现的串口或 firmware log，再逐项打开。

UniXNU 当前 runtime builder 允许的 NativeMetal 构建目标是 macOS 27 和 iOS 27；NativeMetal/AdrenoMetal 脚本没有 iOS 26 target。mayfly 目标是 23G90，所以当前 board 明确关了 GPU addon。先用 CPU/console 证实 XNU、根卷和 launchd；到用户界面需要 GPU 时，再单独把 NativeMetal target 扩到 iOS 26，并按 23G90 的 IOGPU/Metal ABI 审计，而不是设置一个不支持的 native target 让构建过不了。

## 下一步开发次序

1. 用 Android ADB 收集手上 mayfly 的型号、build、FDT、meminfo、iomem、userdata 容量和 block symlink。新加脚本只读采集，不自动提权，结果放 Git 忽略的 out/mayfly-reference。
2. 按 live FDT 修正 DTS 和 UEFI map；补齐 mayfly Mu-Silicium UEFI package、boot header、FDT/initrd/mailbox payload handoff。先做无 XNU 的 UEFI 菜单 fastboot boot。
3. 根据 mayfly UFS 寄存器读数和实际 root GPT，适配 PongUfs transport；把 SMMU slot/bank 选择、LUN wake、4 KiB/512-byte conversion 和 root layout 单测写好，确认 read-only block reads。
4. 完成 iPhone17,1 23G90 KernelCache 与 XNU 12377.121.6 的 prelink ABI 检查、trust cache、OS/SystemOS volume UUID 和 userdata 镜像。先跑 CPU-only kernel 和 launchd。
5. 有 launchd 的设备日志后再把 display、A730/Metal、触控和 Wi-Fi 分开接入。至少重复启动和保留最后日志，才说首版能稳定进系统；一次进 Apple logo 或 UEFI 菜单不算。

目标 iOS IPSW 的直链见主方案中的“固定 iOS 26 镜像”；本次 HakiOS 研究没有下载整份 Apple IPSW，也没有从该仓库复制固件或个人设备数据。
