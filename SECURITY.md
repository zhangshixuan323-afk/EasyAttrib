# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 0.2.x | Yes |
| < 0.2.0 | No |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Instead, report them privately by either:

1. Opening a private security advisory via GitHub Security Advisories (if enabled on the repository), or
2. Emailing **Shixuan Zhang** at **zhangshixuan323@gmail.com** with the subject line `[EasyAttrib Security] <brief summary>`.

Please include:

- A description of the vulnerability and its potential impact.
- Steps to reproduce or a minimal proof of concept.
- The EasyAttrib version, Python version, and operating system.

You can expect an initial acknowledgment within 5 business days.

## Handling Credentials Safely

- Store API keys in `.env` or environment variables (`EASYATTRIB_API_KEY`) rather than committing them to Git.
- Never attach `.env`, `backbone.yaml`, or unredacted provider error dumps to bug reports or pull requests.
- Remember that custom extension entry points (`load_method`, `load_dataset`, `load_model`, and `method.entry` configs) execute trusted local Python code without sandboxing; only load code from trusted sources.
