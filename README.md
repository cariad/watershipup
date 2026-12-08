# WatershipUp

`watershipup` is a Python package and command line tool for uploading static websites to [bunny.net] storage zones.

## Requirements

- Python 3.14 or later
- Your own [bunny.net] account

## Installing

```bash
pip install watershipup
```

## Publishing

`watershipup` needs three values:

- The path of the directory to upload.
- The name of the storage zone to upload to.
- The read-write password for that zone.

The directory and zone are passed on the command line, and the password must be set as the `WATERSHIPUP_PASSWORD` environment variable.

```bash
export WATERSHIPUP_PASSWORD="..."
watershipup --zone example-zone site-dir
```

## Dry runs

Add `--dry-run` to see which files a publish would upload or delete:

```bash
watershipup --dry-run --zone example-zone site-dir
```

## Markdown

Add `--output markdown` to print changes as Markdown:

```bash
watershipup --output markdown --zone example-zone site-dir
```

## Caching check

Add `--hutch-check-caching` to check, before publishing, that [Hutch]'s configuration accounts for the caching of every file. Add `--hutch-config` to give the configuration file's path, or Hutch looks for one itself:

```bash
watershipup --hutch-check-caching --hutch-config hutch.json --zone example-zone site-dir
```

## Exit codes

| Code | Meaning                                          |
| -    | -                                                |
| 0    | The publish or dry run succeeded.                |
| 1    | The publish or dry run failed.                   |
| 2    | An argument or the password is missing or wrong. |
| 3    | Hutch's caching check failed.                    |

[bunny.net]: https://bunny.net
[Hutch]: https://github.com/cariad/hutch
