"""Write the field tables of reference/spec.md from scripts/fields.py (between the fields:begin and fields:end marks).

    py scripts/spec_tables.py           write them
    py scripts/spec_tables.py --check   exit 1 if spec.md is not up to date
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import fields  # noqa: E402
import language  # noqa: E402

SPEC = HERE.parent / "reference" / "spec.md"
BEGIN, END = "<!-- fields:begin (written by scripts/spec_tables.py) -->", "<!-- fields:end -->"


def render(text):
    a, b = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:a] + "\n\n" + fields.tables() + "\n" + text[b:]


def main(argv):
    language.any_letter()
    text = SPEC.read_text(encoding="utf-8")
    new = render(text)
    if "--check" in argv:
        if new != text:
            print("reference/spec.md is out of date: run py scripts/spec_tables.py")
            return 1
        print("OK: spec.md field tables are up to date")
        return 0
    SPEC.write_text(new, encoding="utf-8", newline="\n")
    print("OK: wrote the field tables into %s" % SPEC)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
