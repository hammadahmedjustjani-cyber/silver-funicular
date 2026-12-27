#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parses every PowerShell script in app/lib/ and fails on syntax errors.

    pip install tree-sitter tree-sitter-powershell   (optional, one time)
    python3 tools/check_ps.py

Exits 0 when the scripts parse cleanly (or when tree-sitter is not installed,
so the check stays optional).
"""

import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEARCH_DIRS = [
    os.path.join(ROOT, 'app', 'lib'),
    os.path.join(ROOT, 'pyapp', 'ps'),
]

try:
    from tree_sitter import Language, Parser
    import tree_sitter_powershell
except ImportError:
    print('check_ps: tree-sitter not installed - skipping')
    print('          pip install tree-sitter tree-sitter-powershell')
    sys.exit(0)


def build_parser():
    try:                       # tree-sitter >= 0.22
        return Parser(Language(tree_sitter_powershell.language()))
    except TypeError:          # older API
        lang = Language(tree_sitter_powershell.language())
        parser = Parser()
        parser.set_language(lang)
        return parser


def walk(node, data, out):
    if node.type == 'ERROR' or node.is_missing:
        out.append(node)
    for child in node.children:
        walk(child, data, out)


def main():
    parser = build_parser()
    failed = False

    paths = []
    for folder in SEARCH_DIRS:
        paths.extend(sorted(glob.glob(os.path.join(folder, '*.ps1'))))

    for path in paths:
        data = open(path, 'rb').read()
        tree = parser.parse(data)
        errors = []
        walk(tree.root_node, data, errors)
        rel = os.path.relpath(path, ROOT)
        if errors:
            failed = True
            print('FAIL %s (%d error nodes)' % (rel, len(errors)))
            for node in errors[:8]:
                row, col = node.start_point
                snippet = data[node.start_byte:node.end_byte][:80]
                print('   line %d col %d: %r' % (row + 1, col + 1, snippet))
        else:
            print('OK   %s' % rel)

    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
