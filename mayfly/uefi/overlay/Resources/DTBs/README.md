# 设备树占位目录

不要把从手机或厂商固件提取的 `.dtb` 提交到仓库。构建时使用 `mayfly/dts/mayfly.dts` 生成临时 DTB；第一次真机测试前，再用手机的 live FDT 对照并替换暂定值。
