import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

MAIN = Path(__file__).resolve().parents[1] / "main.py"


class ConversionTest(unittest.TestCase):
    def convert(self, matrices, labels):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            index = []
            for i, data in enumerate(matrices):
                csv = f"input-{i}.csv"
                (root / csv).write_text(data)
                index.append({"filename": csv, "name": f"Graph {i}", "unit": "test"})
            (root / "index.json").write_text(json.dumps(index))
            (root / "labels.json").write_text(json.dumps(labels))
            (root / "config.json").write_text(json.dumps({"index": "index.json", "label": "labels.json", "csv": "."}))
            result = subprocess.run([sys.executable, str(MAIN)], cwd=root, capture_output=True, text=True)
            if result.returncode:
                return result.stderr
            with gzip.open(root / "output/network.json.gz", "rt") as data:
                return json.load(data)

    def test_mixed_directed_undirected_and_empty_graphs(self):
        result = self.convert(
            ["0,2\n2,0\n", "0,-3\n4,0\n", "0,0\n0,0\n"],
            [{"desc": "diagonal"}, {"label": "A"}, {"label": "B"}],
        )
        graphs = result["graphs"]
        self.assertEqual([g["label"] for g in graphs], ["Graph 0", "Graph 1", "Graph 2"])
        self.assertEqual([g["directed"] for g in graphs], [False, True, False])
        self.assertEqual([len(g.get("edges", [])) for g in graphs], [1, 2, 0])
        self.assertEqual(graphs[1]["metadata"], {"unit": "test", "extra_desc": "diagonal"})
        self.assertEqual([e["metadata"]["weight"] for e in graphs[1]["edges"]], [-3.0, 4.0])
        for graph in graphs:
            self.assertEqual([n["label"] for n in graph["nodes"].values()], ["A", "B"])

    def test_singleton_without_edges(self):
        graph = self.convert(["0\n"], [{"label": "A"}])["graph"]
        self.assertEqual(len(graph["nodes"]), 1)
        self.assertFalse(graph.get("edges"))

    def test_rejects_rectangular_matrix(self):
        self.assertIn("square matrix", self.convert(["0,1,0\n1,0,0\n"], []))

    def test_rejects_mismatched_metadata(self):
        self.assertIn("expected 2 label rows", self.convert(["0,1\n1,0\n"], [{"label": "A"}]))
