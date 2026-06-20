"""Small load-balancer simulator for requirement 5."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import cycle
from typing import Iterable, Literal

Strategy = Literal['round_robin', 'least_connections']


@dataclass
class ServerNode:
    name: str
    active_connections: int = 0
    handled_requests: int = 0


def simulate_load_distribution(request_count: int = 100, strategy: Strategy = 'round_robin', servers: Iterable[str] | None = None):
    names = list(servers or ['server-a', 'server-b', 'server-c'])
    nodes = [ServerNode(name=n) for n in names]
    assignments = []

    if strategy == 'round_robin':
        iterator = cycle(nodes)
        for request_id in range(1, request_count + 1):
            node = next(iterator)
            node.handled_requests += 1
            assignments.append({'request': request_id, 'server': node.name})
    elif strategy == 'least_connections':
        for request_id in range(1, request_count + 1):
            node = min(nodes, key=lambda s: (s.active_connections, s.handled_requests, s.name))
            node.active_connections += 1
            node.handled_requests += 1
            assignments.append({'request': request_id, 'server': node.name})
            if request_id % 3 == 0:
                # deterministic completion to keep the demo explainable
                node.active_connections = max(0, node.active_connections - 1)
    else:
        raise ValueError('Unknown strategy. Use round_robin or least_connections.')

    return {
        'strategy': strategy,
        'request_count': request_count,
        'distribution': {node.name: node.handled_requests for node in nodes},
        'assignments_preview': assignments[:15],
        'explanation': (
            'Round-robin gives an even deterministic split.' if strategy == 'round_robin'
            else 'Least-connections sends the next request to the currently least busy server.'
        ),
    }
