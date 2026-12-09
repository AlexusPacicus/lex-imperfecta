"""Fetches the URL its argument gives and prints the first 300 bytes of the body, or the error."""
import sys
import urllib.request

try:
    with urllib.request.urlopen(sys.argv[1], timeout=20) as response:
        print(response.read(300).decode("utf-8", "replace"))
except Exception as e:
    print(f"error: {e!r}")
