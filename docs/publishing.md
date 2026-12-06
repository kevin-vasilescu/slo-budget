# Publishing to PyPI

1. Build: `python -m build`
2. Check: `twine check dist/*`
3. Publish with trusted publishing via GitHub Actions (no token needed).
4. Tag `v0.1.0` and push the tag; the release workflow attaches artifacts.
