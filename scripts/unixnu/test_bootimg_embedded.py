"""Host checks for the mayfly v4 embedded payload transport."""

from pathlib import Path
import struct
import zlib
import json
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from unixnu import bootimg


class EmbeddedPayloadBootImage(unittest.TestCase):
    def test_embedded_payload_updates_arm64_image_size_and_leaves_ramdisk_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Resources/Scripts').mkdir(parents=True)
            (root / 'Resources/Scripts/mkbootimg.py').write_text('# fixture\n')
            fd = root / 'firmware.fd'
            fd.write_bytes(b'F' * 64)
            dtb = root / 'mayfly.dtb'
            dtb.write_bytes(b'\xd0\x0d\xfe\xed\x00\x00\x00\x08')
            payload = root / 'payload.img'
            packed = b'UNXNFAT1' + b'packed payload bytes'
            payload.write_bytes(packed)
            output = root / 'boot.img'
            shim = bytearray(192)
            shim[56:60] = b'ARM\x64'
            struct.pack_into('<QQ', shim, 8, 0xA7100000, len(shim) + fd.stat().st_size)
            ctx = SimpleNamespace(
                board={'bootimg': {'image': {
                    'header_version': 4,
                    'pagesize': 4096,
                    'embed_ramdisk_in_kernel': True,
                    'ramdisk_compression': 'none',
                }}},
                work=root,
                tree=root,
            )

            def fake_mkbootimg(command, **kwargs):
                kernel = Path(command[command.index('--kernel') + 1]).read_bytes()
                ramdisk = Path(command[command.index('--ramdisk') + 1]).read_bytes()
                self.assertEqual(ramdisk, b'')
                header = bytearray(4096)
                header[:8] = b'ANDROID!'
                struct.pack_into('<4I', header, 8, len(kernel), len(ramdisk), 0, 1580)
                struct.pack_into('<I', header, 40, 4)
                Path(command[command.index('-o') + 1]).write_bytes(
                    bytes(header) + kernel + b'\0' * ((-len(kernel)) & 4095)
                )

            with patch.object(bootimg, 'settings', return_value=(
                    {'header_version': 4, 'pagesize': 4096, 'embed_ramdisk_in_kernel': True,
                     'ramdisk_compression': 'none'},
                    0xA7100000, fd.stat().st_size, True, {})), \
                 patch.object(bootimg, 'compile_shim', return_value=bytes(shim)), \
                 patch.object(bootimg, 'run', side_effect=fake_mkbootimg):
                result = bootimg.build(ctx, root, fd, dtb, payload, output)

            self.assertEqual(result, output)
            report = (root / 'boot.json').read_text()
            self.assertIn('"ramdisk_bytes": 0', report)
            image = output.read_bytes()
            kernel_size = struct.unpack_from('<I', image, 8)[0]
            kernel = image[4096:4096 + kernel_size]
            self.assertEqual(kernel[:2], b'\x1f\x8b', (kernel_size, image[0:64], kernel[:16]))
            unpacker = zlib.decompressobj(16 + zlib.MAX_WBITS)
            unpacked = unpacker.decompress(kernel)
            self.assertEqual(unpacker.unused_data, dtb.read_bytes())
            expected_payload = packed + b'\0' * ((-len(packed)) & 4095)
            expected_shim = bytearray(shim)
            struct.pack_into('<Q', expected_shim, 16, 192 + fd.stat().st_size + len(expected_payload))
            self.assertEqual(unpacked[192 + fd.stat().st_size:], expected_payload)
            self.assertEqual(unpacked[:192 + fd.stat().st_size], bytes(expected_shim) + fd.read_bytes())
            self.assertEqual(struct.unpack_from('<Q', unpacked, 16)[0], 192 + fd.stat().st_size + len(expected_payload))

    def test_empty_payload_menu_image_reports_v4_and_no_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Resources/Scripts').mkdir(parents=True)
            (root / 'Resources/Scripts/mkbootimg.py').write_text('# fixture\n')
            fd = root / 'firmware.fd'
            fd.write_bytes(b'F' * 64)
            dtb = root / 'mayfly.dtb'
            dtb.write_bytes(b'\xd0\x0d\xfe\xed\x00\x00\x00\x08')
            output = root / 'boot.img'
            ctx = SimpleNamespace(board={'bootimg': {'image': {'header_version': 4, 'pagesize': 4096,
                                                              'kernel_compression': 'none',
                                                              'ramdisk_compression': 'none'}}},
                                  work=root, tree=root)

            def fake_mkbootimg(command, **kwargs):
                kernel = Path(command[command.index('--kernel') + 1]).read_bytes()
                ramdisk = Path(command[command.index('--ramdisk') + 1]).read_bytes()
                self.assertEqual(ramdisk, b'')
                header = bytearray(4096)
                header[:8] = b'ANDROID!'
                struct.pack_into('<4I', header, 8, len(kernel), 0, 0, 1580)
                struct.pack_into('<I', header, 40, 4)
                Path(command[command.index('-o') + 1]).write_bytes(
                    bytes(header) + kernel + b'\0' * ((-len(kernel)) & 4095)
                )

            with patch.object(bootimg, 'settings', return_value=(
                    {'header_version': 4, 'pagesize': 4096, 'kernel_compression': 'none',
                     'ramdisk_compression': 'none'}, 0xA7100000, fd.stat().st_size, True, {})):
                with patch.object(bootimg, 'compile_shim', return_value=b'SHIM'):
                    with patch.object(bootimg, 'run', side_effect=fake_mkbootimg):
                        bootimg.build(ctx, root, fd, dtb, None, output)

            report = json.loads((root / 'boot.json').read_text())
            self.assertEqual(report['header_version'], 4)
            self.assertEqual(report['ramdisk_bytes'], 0)
            self.assertIs(report['payload_included'], False)


if __name__ == '__main__':
    unittest.main()
