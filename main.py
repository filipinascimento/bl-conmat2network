#!/usr/bin/env python
"""Convert indexed square connectivity matrices into Brainlife networks."""

import json
from pathlib import Path
import sys

import jgf
import numpy as np


def load_csv_matrix(path):
    matrix = np.loadtxt(path, delimiter=",", ndmin=2)
    if not matrix.size or matrix.shape[0] != matrix.shape[1] or not np.isfinite(matrix).all():
        raise ValueError(f"{path}: expected a non-empty, square matrix of finite numbers.")
    return matrix


def convert(index, labels, csv_directory):
    if not isinstance(index, list) or not index:
        raise ValueError("The index must be a non-empty JSON array of matrix entries.")
    if not isinstance(labels, list) or not all(isinstance(row, dict) for row in labels):
        raise ValueError("The label file must be a JSON array of metadata objects.")

    graphs = []
    for entry in index:
        filename = entry["filename"]
        matrix = load_csv_matrix(Path(csv_directory) / filename)
        n = matrix.shape[0]
        properties = {key: value for key, value in entry.items() if key not in ("name", "filename")}
        node_labels = labels
        if len(labels) == n + 1:
            # brainlife conmat convention: one leading row describes the diagonal.
            properties.update(("extra_" + key, value) for key, value in labels[0].items())
            node_labels = labels[1:]
        elif labels and len(labels) != n:
            raise ValueError(
                f"{filename}: expected {n} label rows or {n + 1} with a leading metadata row."
            )

        nodes = {}
        for idx, row in enumerate(node_labels):
            for key, value in row.items():
                nodes.setdefault(key, {})[idx] = value

        directed = not np.allclose(matrix, matrix.T)
        # Keep one triangle for an undirected graph, and all oriented edges otherwise.
        weights_matrix = matrix if directed else np.triu(matrix)
        source, target = np.nonzero(weights_matrix)
        graph = {
            "label": entry.get("name", ""),
            "node-count": n,
            "directed": directed,
            "edges": list(zip(source.tolist(), target.tolist())),
            "network-properties": properties,
            "node-properties": nodes,
        }
        if source.size:
            graph["edge-properties"] = {"weight": matrix[source, target]}
        graphs.append(graph)
    return graphs


def load_json(path):
    with open(path) as fd:
        return json.load(fd)


def main(config_filename="config.json"):
    config = load_json(config_filename)
    graphs = convert(load_json(config["index"]), load_json(config["label"]), config["csv"])
    output = Path("output")
    output.mkdir(exist_ok=True)
    # jgf.conmat.save attempts to serialize a full weight array for an edgeless matrix.
    jgf.save(graphs, str(output / "network.json.gz"), compressed=True)


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "config.json")
    except (KeyError, TypeError, ValueError) as exc:
        raise SystemExit(f"Cannot convert connectivity matrices: {exc}")
