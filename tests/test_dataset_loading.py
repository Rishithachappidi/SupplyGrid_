import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from src.backend.planning_v1.build_supply_chain_graph_v1 import FILES, dataset_table_paths, load_tables


class DatasetLoadingTests(unittest.TestCase):
    def test_zip_reads_nested_csvs_and_rejects_ambiguous_names(self):
        with tempfile.TemporaryDirectory() as scratch:
            archive = Path(scratch) / 'dataset.zip'
            with ZipFile(archive, 'w') as dataset:
                for filename in FILES.values():
                    dataset.writestr(f'snapshot/{filename}', 'row\narchived\n')

            tables = load_tables(archive)
            self.assertEqual(set(tables), set(FILES))
            self.assertEqual({table.at[0, 'row'] for table in tables.values()}, {'archived'})

            with ZipFile(archive, 'a') as dataset:
                dataset.writestr(f'other/{FILES["suppliers"]}', 'row\nambiguous\n')
            with self.assertRaisesRegex(ValueError, r'01_suppliers\.csv \(found 2\)'):
                load_tables(archive)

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
