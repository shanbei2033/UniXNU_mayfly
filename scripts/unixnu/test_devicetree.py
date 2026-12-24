#!/usr/bin/env python3
"""Board-specific device-tree properties keep their documented ADT types."""
import struct
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unixnu.devicetree import FdtNode, hardware_properties


class MayflyDeviceTreePropertyTests(unittest.TestCase):
    def test_ufs_stream_id_is_exported_as_little_endian_u32(self):
        root = FdtNode('/')
        root.properties = {
            '#address-cells': struct.pack('>I', 2),
            '#size-cells': struct.pack('>I', 2),
        }
        ufs = FdtNode('ufs@1d84000', parent=root)
        ufs.properties = {
            'unixnu,adt-name': b'ufs\0',
            'compatible': b'unixnu,mayfly-ufs\0qcom,ufshc\0',
            'reg-names': b'ufs_mem\0ufs_ice\0ufs_ice_hwkm\0',
            'reg': struct.pack('>12I',
                0, 0x01d84000, 0, 0x3000,
                0, 0x01d88000, 0, 0x8000,
                0, 0x01d90000, 0, 0x9000),
            'unixnu,ufs-stream-id': struct.pack('>I', 0xe0),
        }
        exported = dict(hardware_properties(ufs, {}, 0x01000000))
        self.assertEqual(exported['compatible'], b'unixnu,mayfly-ufs\0qcom,ufshc\0')
        self.assertEqual(exported['reg-names'], b'ufs_mem\0ufs_ice\0ufs_ice_hwkm\0')
        self.assertEqual(exported['unixnu,ufs-stream-id'], struct.pack('<I', 0xe0))
        self.assertEqual(struct.unpack('<6Q', exported['reg']),
                         (0x00d84000, 0x3000, 0x00d88000, 0x8000, 0x00d90000, 0x9000))


if __name__ == '__main__':
    unittest.main()
