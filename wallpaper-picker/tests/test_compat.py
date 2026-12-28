import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # Make the local backend importable for discovery and direct runs.

from compat import prepare_project, repair_package


def package(files):
    table, body, offset = [], [], 0
    for name, content in files:
        table.append(struct.pack('<I', len(name)) + name + struct.pack('<II', offset, len(content)))
        body.append(content)
        offset += len(content)
    return b'\x08\x00\x00\x00PKGV0008' + struct.pack('<I', len(files)) + b''.join(table + body)


class CompatibilityTests(unittest.TestCase):
    def test_missing_varying_and_other_assets_preserved(self):
        shader = b'#if MODE == 0\nvarying vec2 v_TexCoordNoise;\nfloat x = v_Bounds.x;\n#endif'
        original = package([(b'shaders/effects/foliagesway.frag', shader), (b'scene.json', b'{"objects":[]}')])
        repaired = repair_package(original)
        expected = package([(b'shaders/effects/foliagesway.frag', shader.replace(
            b'varying vec2 v_TexCoordNoise;', b'varying vec2 v_TexCoordNoise;\nvarying vec2 v_Bounds;')),
            (b'scene.json', b'{"objects":[]}')])
        self.assertEqual(repaired, expected)
        self.assertIsNone(repair_package(repaired))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / 'workshop' / '123'
            project.mkdir(parents=True)
            (project / 'scene.pkg').write_bytes(original)
            (project / 'project.json').write_text('{"type":"scene","file":"scene.json"}')
            with patch('compat.CACHE', root / 'cache'):
                target = prepare_project(project)
                self.assertEqual((target / 'scene.pkg').read_bytes(), expected)
                self.assertFalse((target / 'project.json').is_symlink())
                self.assertEqual(prepare_project(project), target)
            self.assertEqual((project / 'scene.pkg').read_bytes(), original)

    def test_unknown_truncated_and_unaffected_packages_unchanged(self):
        self.assertIsNone(repair_package(b'unknown'))
        self.assertIsNone(repair_package(b'\x08\x00\x00\x00PKGV0008'))
        self.assertIsNone(repair_package(package([(b'scene.json', b'{}')])))


if __name__ == '__main__':
    unittest.main()
