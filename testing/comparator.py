import json
from itertools import zip_longest
from artifacts import require, encode


def unique(pairs):
    d = dict(pairs)
    require(len(d) == len(pairs), "duplicate JSON field")
    return d


def read_trace(path):
    return [
        json.loads(line, object_pairs_hook=unique)
        for line in path.read_bytes().splitlines()
    ]


def difference(expected, actual, path=""):
    if type(expected) is type(actual):
        if isinstance(expected, dict) and expected.keys() == actual.keys():
            for key in sorted(expected):
                diff = difference(expected[key], actual[key], path + "." + key)
                if diff:
                    return diff
            return
        if isinstance(expected, list) and len(expected) == len(actual):
            for i, (left, right) in enumerate(zip(expected, actual)):
                diff = difference(left, right, f"{path}[{i}]")
                if diff:
                    return diff
            return
        if encode(expected) == encode(actual):
            return
    return dict(field=path, expected=expected, actual=actual)


def compare(expected, actual):
    if not actual:
        return dict(type="missing trace", expected=expected[0], actual=None, sequence=1)
    for n, (left, right) in enumerate(zip_longest(expected, actual), 1):
        diff = difference(left, right)
        if diff:
            if len(actual) > len(expected):
                kind = "extra TX"
            elif len(actual) < len(expected):
                kind = "missing TX"
            elif n > 1 and sorted(
                encode({k: v for k, v in e.items() if k != "sequence"})
                for e in expected
            ) == sorted(
                encode({k: v for k, v in e.items() if k != "sequence"})
                for e in actual
                if isinstance(e, dict)
            ):
                kind = "order"
            else:
                kind = "mismatch"
            return dict(sequence=n, type=kind, **diff)
