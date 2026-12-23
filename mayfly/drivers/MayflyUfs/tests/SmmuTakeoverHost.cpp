// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <vector>
#include "../SmmuTakeover.h"

namespace {
struct FakeSmmu {
  std::vector<uint32_t> words = std::vector<uint32_t>(0x100000 / 4);
  uint32_t read(unsigned offset) const { return offset / 4 < words.size() ? words[offset / 4] : 0; }
  void write(unsigned offset, uint32_t value) { words.at(offset / 4) = value; }
};

FakeSmmu fixture()
{
  FakeSmmu smmu;
  smmu.write(0x20, (1U << 30) | 113); // AArch64 stage 1; 113 stream-match groups.
  smmu.write(0x24, 75);              // Live hardware reports 75 banks: CB 74 is last.
  smmu.write(0x28, 0x1555);          // 48-bit address widths and VA64.
  return smmu;
}

void require(bool value, const char *caseName)
{
  if (!value) {
    std::fprintf(stderr, "FAIL: %s\n", caseName);
    std::exit(1);
  }
}

void testFreshTakeover()
{
  auto smmu = fixture();
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error && plan.slot == 0 && plan.bank == 74 && plan.pages == 2, "fresh mayfly takeover chooses CB 74");
  auto write = [&smmu](unsigned offset, uint32_t value) { smmu.write(offset, value); };
  require(configureUfsSmmu(plan, 0xe0, read, write) == nullptr, "fresh takeover writes and reads back");
  require(smmu.read(0x800) == (0x80000000U | 0xe0) && smmu.read(0xc00) == 74, "SID e0 uses CB 74");
  require(smmu.read(0x1000 + 4 * 74) == 0x10000 && smmu.read(0x1800 + 4 * 74) == 1, "CB 74 is 64-bit bypass");
}

void testExactFirmwareMappingMoves()
{
  auto smmu = fixture();
  smmu.write(0x800, 0x80000000U | 0xe0);
  smmu.write(0xc00, 70); // exact SID mapping from firmware to a different bypass bank
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error && plan.migrate && plan.slot == 0 && plan.previousBank == 70 && plan.bank == 74,
          "exact firmware mapping is moved after the caller quiesces UFS");
}

void testMaskedMappingRefuses()
{
  auto smmu = fixture();
  smmu.write(0x800, 0x80000000U | (1U << 16) | 0xe0);
  smmu.write(0xc00, 70);
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(plan.error && std::strcmp(plan.error, "conflicting UFS stream mapping") == 0,
          "masked SID mapping is rejected");
}

void testOccupiedLastBankFallsBack()
{
  auto smmu = fixture();
  smmu.write(0x800, 0x80000000U | 0x123);
  smmu.write(0xc00, 74);
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error && plan.bank == 73 && plan.slot == 1, "occupied last context is left alone and previous bank is used");
}

void testDmaWidthAndStreamExhaustion()
{
  auto smmu = fixture();
  smmu.write(0x28, 1U << 12); // 32-bit input/output/translation widths only
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto high = planUfsSmmu(0xe0, 0x100000000ULL, 4096, read, 78, 120);
  require(high.error && std::strcmp(high.error, "DMA exceeds SMMU address width") == 0, "unreachable DMA range is rejected");

  smmu = fixture();
  for (unsigned i = 0; i < 113; ++i) {
    smmu.write(0x800 + 4 * i, 0x80000000U | (0x100 + i));
    smmu.write(0xc00 + 4 * i, 0);
  }
  auto none = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(none.error && std::strcmp(none.error, "no free stream-match group") == 0, "full stream table refuses takeover");
}
}

int main()
{
  testFreshTakeover();
  testExactFirmwareMappingMoves();
  testMaskedMappingRefuses();
  testOccupiedLastBankFallsBack();
  testDmaWidthAndStreamExhaustion();
  std::puts("PASS: mayfly SM8475 SMMU planner model (six cases); this is a host test, not hardware evidence");
}
