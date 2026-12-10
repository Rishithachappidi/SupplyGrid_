import tempfile
import unittest
from pathlib import Path

from build_supply_chain_graph import FILES, dataset_table_paths, load_tables


class DatasetLoadingTests(unittest.TestCase):
    def test_directory_manifest_tracks_the_tables_loaded(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            nested = root / 'data'
            nested.mkdir()

            for directory, label in ((nested, 'nested'), (root, 'root')):
                for filename in FILES.values():
                    (directory / filename).write_text(f'row\n{label}\n', encoding='utf-8')
                with self.subTest(directory=directory):
                    paths = dataset_table_paths(root)
                    tables = load_tables(root)
                    self.assertEqual({path.parent for path in paths.values()}, {directory})
                    self.assertEqual({table.at[0, 'row'] for table in tables.values()}, {label})
