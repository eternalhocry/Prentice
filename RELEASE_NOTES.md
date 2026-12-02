# Prentice 0.2.0

Prentice is a local developer workbench for Windows, macOS, and Linux. This release adds a multi-purpose toolbox for everyday project work.

## What's new

- Run detected Python, Node.js, Rust, Go, Java, .NET, and Make tasks from the selected project.
- Search source files by text or regular expression, filter by filename, and open a result in the system's default editor.
- Format JSON and validate TOML locally.
- Generate, copy, or save a .gitignore from selected language and operating-system rules.
- Use the same tools in Turkish, English, German, or Russian.

## Privacy and execution

Prentice has no account, AI service, or external API integration. Source search and data validation run locally. Project task buttons show the command and run it only after an explicit click in the built-in terminal.

## Windows package

The Windows release contains a portable, one-file executable and an optional multilingual setup wizard. macOS releases contain architecture-specific Prentice.app bundles. Linux releases contain an amd64 Debian package for Ubuntu 24.04 and compatible distributions. Rust source is included; the optional Rust scanner is compiled when Cargo is available. Without Cargo, project scans use the Python implementation.

The macOS app bundles are not signed or notarized. Windows and Debian packages are not digitally signed yet. These platform trust signatures require the publisher's signing certificates and credentials.
