# iPhone17,1 / 23G90 KernelCache audit

This report was produced on 2026-12-23 by reading only the `KernelCache` ZIP
member through the Apple CDN range reader. The complete IPSW was not downloaded.

| Item | Result |
| --- | --- |
| IPSW | iPhone17,1 iOS 26.6.2 (23G90) |
| BuildManifest identity | D93AP / `d93ap`, AP chip `0x8140`, board `0x0c` |
| ZIP member | `kernelcache.release.iphone17` |
| compressed member bytes | 22,077,582 |
| IM4P/LZFSE payload bytes | 22,077,198 |
| decoded Mach-O bytes | 72,581,120 |
| Mach-O magic | `MH_MAGIC_64` (`cf fa ed fe`) |
| decoded SHA-256 | `306b2588429739eb3c6b9d9a7633c260840729cdaa29532bf448ba957f258aac` |
| kernel string | `Darwin Kernel Version 25.6.0 ... xnu-12377.162.14~4/RELEASE_ARM64_T8140` |
| arm64e marker | present in the embedded prelink metadata |

The public XNU checkout currently pinned by this project is `xnu-12377.121.6`,
so the profile records that as the source baseline and keeps the decoded
`12377.162.14~4` value as a separate donor-kernel fact. This is a real ABI gap;
the first kernel build must compare symbols and prelink offsets before using the
result on a phone. CPU page size is still not claimed from this string audit;
the 16 KiB choice remains based on mayfly hardware evidence and the matching
iOS 26 work on Zorn, and needs a direct KernelCache/dyld check.

The profile now includes the 31 platform/storage roots from the adjacent iOS 26
profile. A direct metadata check found all 31 identifiers in this 23G90
KernelCache and a dependency closure of 38 entries including the required KPI
bundles. The AMFI early-security initializer address is deliberately still
unset: the stripped AMFI image does not expose that function as a property, so
it must be identified from its machine-code pattern after the native kernel ABI
is available.

For that later audit, the 23G90 AMFI image's executable range is
`0xfffffff008ed4e60..0xfffffff008efd228` (end address excluded). This is only
the search range, not an initializer address.
