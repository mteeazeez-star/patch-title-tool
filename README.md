# patch-title-tool

A small Python command-line tool for writing and checking patch / contribution
titles in the `subsystem: summary` format used by projects like the Linux kernel.

## Usage

Generate a title:

    python patch_title_tool.py generate --subsystem net --summary "fix skb leak" --patch-prefix
    # [PATCH] net: fix skb leak

Lint a title:

    python patch_title_tool.py lint "net: fix skb leak"
    # No issues found.

## Tests

    python -m unittest -v

## License

MIT
