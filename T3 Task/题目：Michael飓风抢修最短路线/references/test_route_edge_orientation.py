"""Route snapping must preserve topology when stored pixel order is reversed."""
import unittest

import networkx as nx
import numpy as np

from dora.tools.analysis import _split_edge_at_pixel, shortest_path_on_intact_roads


def line_graph(reverse):
    graph = nx.Graph()
    graph.add_node(0, xy=(0, 0))
    graph.add_node(1, xy=(0, 10))
    pixels = [(0, col) for col in range(11)]
    graph.add_edge(0, 1, pixels=list(reversed(pixels)) if reverse else pixels,
                   length=10.0, damaged=False)
    return graph


class RouteEdgeOrientationTests(unittest.TestCase):
    def test_reverse_edge_split_keeps_the_correct_endpoint_connections(self):
        graph = line_graph(True)
        middle = _split_edge_at_pixel(graph, 0, 1, (0, 3))
        self.assertEqual(graph.nodes[middle]["xy"], (0, 3))
        self.assertEqual(graph[0][middle]["length"], 3.0)
        self.assertEqual(graph[middle][1]["length"], 7.0)
        for u, v, data in graph.edges(data=True):
            endpoints = {data["pixels"][0], data["pixels"][-1]}
            self.assertEqual(endpoints, {graph.nodes[u]["xy"], graph.nodes[v]["xy"]})

    def check_route(self, reverse):
        distance, pixels, start, end, damaged, failed = shortest_path_on_intact_roads(
            line_graph(reverse), (0, 1), (0, 7), snap_buffer_px=2)
        self.assertFalse(failed)
        self.assertFalse(damaged)
        self.assertEqual(distance, 6.0)
        self.assertEqual(start, (0, 1))
        self.assertEqual(end, (0, 7))
        self.assertEqual(pixels[0], start)
        self.assertEqual(pixels[-1], end)
        self.assertTrue(np.all(np.linalg.norm(np.diff(pixels, axis=0), axis=1) == 1))

    def test_two_snaps_on_a_reverse_edge_form_a_continuous_route(self):
        self.check_route(True)

    def test_two_snaps_on_a_forward_edge_keep_working(self):
        self.check_route(False)


if __name__ == "__main__":
    unittest.main()
