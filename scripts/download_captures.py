"""Download the Mordor/OTRF captures used in the study into data/raw, reproducibly.

The final report requires that a reader can rebuild the main table, and Mordor is public, so the
download step is scripted. Record: source URL, commit or release, licence, size, and a checksum per file.
Respect data.max_captures and data.capture_allowlist from the config.
"""


def main() -> None:
    raise NotImplementedError


if __name__ == "__main__":
    main()
