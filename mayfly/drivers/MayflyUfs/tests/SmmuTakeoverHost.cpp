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

void testExistingBypassIsReused()
{
  auto smmu = fixture();
  smmu.write(0x800, 0x80000000U | 0xe0);
  smmu.write(0xc00, 74);
  smmu.write(0x1000 + 4 * 74, 0x10000);
  smmu.write(0x1800 + 4 * 74, 1);
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error && plan.reuse && !plan.migrate && plan.bank == 74,
          "exact firmware bypass mapping is reused");
  auto write = [&smmu](unsigned offset, uint32_t value) { smmu.write(offset, value); };
  require(configureUfsSmmu(plan, 0xe0, read, write) == nullptr,
          "existing bypass mapping passes readback");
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

void testDuplicateAndNonTranslationMappingsRefuse()
{
  auto smmu = fixture();
  smmu.write(0x800, 0x80000000U | 0xe0);
  smmu.write(0xc00, 70);
  smmu.write(0x804, 0x80000000U | 0xe0);
  smmu.write(0xc04, 71);
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto duplicate = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(duplicate.error &&
              ufsSmmuErrorEquals(duplicate.error, "conflicting UFS stream mapping"),
          "duplicate SID mappings are rejected");

  smmu = fixture();
  smmu.write(0x800, 0x80000000U | 0xe0);
  smmu.write(0xc00, 70 | (1U << 16)); // bypass/fault rather than translation
  auto nonTranslation = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(nonTranslation.error &&
              ufsSmmuErrorEquals(nonTranslation.error, "conflicting UFS stream mapping"),
          "non-translation firmware mappings are rejected");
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

void testConfigureReadbackRefusal()
{
  auto smmu = fixture();
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error, "readback refusal starts from a valid plan");
  smmu.write((plan.pages + plan.bank) * 4096, 1);
  auto write = [](unsigned, uint32_t) {};
  const char *error = configureUfsSmmu(plan, 0xe0, read, write);
  require(error && std::strcmp(error, "SMMU bypass disable readback") == 0,
          "bypass disable readback failure is reported");
}

void testStreamContextReadbackRefusal()
{
  auto smmu = fixture();
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto plan = planUfsSmmu(0xe0, 0xa9000000, 139264, read, 78, 120);
  require(!plan.error, "stream readback refusal starts from a valid plan");
  auto write = [&smmu, &plan](unsigned offset, uint32_t value) {
    if (offset == 0xc00 + 4 * plan.slot) return;
    smmu.write(offset, value);
  };
  const char *error = configureUfsSmmu(plan, 0xe0, read, write);
  require(error && ufsSmmuErrorEquals(error, "SMMU stream context readback"),
          "stream context readback failure is reported");
}

void testCapabilityAndDmaBoundaries()
{
  auto smmu = fixture();
  smmu.write(0x20, 113); // AArch64 stage 1 is not advertised.
  auto read = [&smmu](unsigned offset) { return smmu.read(offset); };
  auto unsupported = planUfsSmmu(0xe0, 0xa9000000, 4096, read, 78, 120);
  require(unsupported.error &&
              ufsSmmuErrorEquals(unsupported.error, "SMMU AArch64 stage 1 unsupported"),
          "unsupported SMMU stage is rejected");

  smmu = fixture();
  smmu.write(0x28, 1U << 12); // 32-bit DMA address limit.
  auto lastPage = planUfsSmmu(0xe0, 0xfffff000ULL, 4096, read, 78, 120);
  require(!lastPage.error, "DMA range ending exactly at the address limit is accepted");
  auto overflow = planUfsSmmu(0xe0, 0xfffff001ULL, 4096, read, 78, 120);
  require(overflow.error &&
              ufsSmmuErrorEquals(overflow.error, "DMA exceeds SMMU address width"),
          "DMA range crossing the address limit is rejected");

  smmu = fixture();
  auto noBanks = planUfsSmmu(0xe0, 0xa9000000, 4096, read, 0, 120);
  require(noBanks.error &&
              ufsSmmuErrorEquals(noBanks.error, "empty SMMU ownership/capability range"),
          "empty board bank ownership is rejected");
}
}

int main()
{
  testFreshTakeover();
  testExactFirmwareMappingMoves();
  testExistingBypassIsReused();
  testMaskedMappingRefuses();
  testDuplicateAndNonTranslationMappingsRefuse();
  testOccupiedLastBankFallsBack();
  testDmaWidthAndStreamExhaustion();
  testConfigureReadbackRefusal();
  testStreamContextReadbackRefusal();
  testCapabilityAndDmaBoundaries();
  std::puts("PASS: mayfly SM8475 SMMU planner model (fourteen cases); this is a host test, not hardware evidence");
}
