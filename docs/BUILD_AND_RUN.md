# Build and run

Follow the [installation and verification commands](../README.md). Use the repository root so Streamlit loads the static serving and theme configuration.

First run seeds an empty data directory from all five sample files. A partial set of live records stops loading. Restore a consistent backup before continuing. The sample menu has ten dishes and two generic workstations.

For a disposable demonstration, copy app.py, requirements.txt, ui, backend, static, .streamlit/config.toml and data/sample into a fresh directory with the same structure. Run there. Avoid copying the live JSON files or private secrets.

See the [demonstration script](DEMO_SCRIPT.md) for an end-to-end walkthrough.
