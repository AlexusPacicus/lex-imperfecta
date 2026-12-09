"""Appends its second argument and a newline to the file its first argument names."""
import sys

with open(sys.argv[1], "a", encoding="utf-8") as f:
    f.write(sys.argv[2] + "\n")
