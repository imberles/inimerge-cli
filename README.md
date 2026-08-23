# inimerge-cli

Merge layered INI configuration files: later layers override earlier keys, and every surviving key keeps a pointer to the file that wrote it.

## Quick start

```console
$ python -m inimerge base.ini local.ini --out merged.ini --report provenance.csv
report: 6 key(s) -> provenance.csv
merged 2 layer(s): 3 section(s), 6 key(s), 2 override(s)
```

The first file holds defaults, the second holds host-specific overrides, and the flattened result lands in `merged.ini`:

```ini
[db]
host = db.internal
port = 5432
```

A single layer works too, which is handy for normalising a file that was edited by hand:

```console
$ python -m inimerge messy.ini --out clean.ini
merged 1 layer(s): 4 section(s), 11 key(s), 0 override(s)
```

## How it works

Each layer is parsed in file order. Sections and keys keep their first-seen position, so output is stable across runs. A key written twice inside one file keeps the last value; a key written again in a later layer replaces the earlier value and is listed as an override. Keys are case sensitive, values are copied verbatim, and `#` or `;` inside a value stays untouched.

## Options

| Argument | Meaning |
| --- | --- |
| `inputs` | one or more INI files, lowest priority first |
| `--out PATH` | write the merged document; stdout when omitted |
| `--report PATH` | CSV of `section,key,value,source` |
| `--dry-run` | parse and merge, write no files |
| `--quiet` | drop the summary on stderr |

Exit status is `0` on success and `2` when a layer cannot be read or parsed, or when a target cannot be written. `python -m inimerge --help` prints the same table.

## Provenance report

The CSV answers "where did this value come from" after several layers have been stacked:

```
section,key,value,source
db,host,db.internal,local.ini
db,port,5432,base.ini
```

The `source` column holds the path exactly as passed on the command line, which keeps the report readable in build logs.

## Project layout

```
inimerge.py        parser, merge, render, CLI
tests/             unittest suites for merge rules and CLI paths
pyproject.toml     package metadata and console script
```

## Development and tests

```console
git clone https://github.com/imberles/inimerge-cli
cd inimerge-cli
python -m unittest discover -s tests -v
```

The suite builds its fixtures in temporary directories, so it never reads or writes real configuration.

## Limitations

No interpolation, no multi-line values, and no comment preservation: the merger rewrites the document with one `key = value` per line. Empty sections survive the merge but contribute no keys. License terms are in `LICENSE`.
