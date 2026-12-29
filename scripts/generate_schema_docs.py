import os
import sys
import importlib
import pkgutil

# Add src/ to the Python path so we can resolve zbxtemplar without it being installed
src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, src_dir)

from zbxtemplar.dicts.Schema import Schema
import zbxtemplar
from zbxtemplar import zabbix_8_0


REFERENCE_ORDER = {
    "Scroll": 10,
    "SuperAdmin": 11,
    "Macro": 12,
    "Decree": 20,
    "UserGroup": 30,
    "SamlProvider": 40,
    "SamlProvisionGroup": 41,
    "SamlProvisionMedia": 42,
    "User": 50,
    "UserMedia": 51,
    "Token": 52,
    "EncryptionDecree": 70,
    "Encryption": 71,
    "HostEncryption": 72,
    "AutoregistrationEncryption": 73,
}


def load_all_modules():
    """Dynamically import every file in the zbxtemplar package to register subclasses."""
    package = zbxtemplar
    for _, modname, ispkg in pkgutil.walk_packages(package.__path__, package.__name__ + '.'):
        if modname.endswith('.__main__') or 'main' in modname.split('.')[-1]:
            continue
        try:
            importlib.import_module(modname)
        except Exception as e:
            # Skip safely if there are any import errors on specific files
            print(f"Warning: skipped {modname} due to import error: {e}")


def iter_subclasses(cls, seen=None):
    """Yield all recursive subclasses of cls."""
    if seen is None:
        seen = set()
    for subclass in cls.__subclasses__():
        if subclass in seen:
            continue
        seen.add(subclass)
        yield subclass
        yield from iter_subclasses(subclass, seen)


def reference_sort_key(cls):
    return REFERENCE_ORDER.get(cls.__name__, 1000), cls.__name__


def field_line(field):
    req_str = "Optional" if field.optional else "**Required**"
    type_str = f"*{field.str_type}*" if field.str_type else ""
    desc = f": {field.description}" if field.description else ""
    return f"* `{field.key}` ({req_str}, {type_str}){desc}"


def generate():
    load_all_modules()
    
    # Set output to doc/decree_reference.md relative to the root project struct
    docs_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "doc"))
    os.makedirs(docs_dir, exist_ok=True)
    out_file = os.path.join(docs_dir, "decree_reference.md")
    
    lines = [
        "# Decree Configuration Reference",
        "",
        "> This document is automatically generated from the Python source code.",
        "> Any edits or new parameters should be added directly to the `_SCHEMA` definitions in Python.",
        "",
        "---",
        ""
    ]
    
    # Keep reference docs in top-down usage order, then alphabetically for any new schemas.
    subclasses = sorted(iter_subclasses(Schema), key=reference_sort_key)
    
    for cls in subclasses:
        if cls.__dict__.get("_OMIT_FROM_SCHEMA_DOCS", False):
            continue
        if cls.__base__.__name__ == cls.__name__:
            continue  # version variant: documented in its base class section

        schema = getattr(cls, "_SCHEMA", [])
        if not schema:
            print(f"  [WARNING] Class '{cls.__name__}' has no _SCHEMA defined!")
            continue
            
        lines.append(f"## {cls.__name__}")
        
        # Include a docstring if the Python class has one
        if cls.__doc__:
            doc_str = ' '.join(cls.__doc__.strip().split('\n'))
            lines.append(f"{doc_str}\n")
        else:
            print(f"  [WARNING] Class '{cls.__name__}' is missing a docstring!")
            
        variant = getattr(zabbix_8_0, cls.__name__, cls)
        for field in variant._SCHEMA:
            if not field.description:
                print(f"  [WARNING] Field '{cls.__name__}.{field.key}' is missing a description!")

        base_lines = [field_line(field) for field in schema]
        lines += base_lines
        changed = [line for line in map(field_line, variant._SCHEMA) if line not in base_lines]
        if changed:
            lines += ["", "Zabbix 8.0 and later:", "", *changed]

        lines.append("")
        
    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
        
    print(f"Successfully generated schema documentation: {out_file}")


if __name__ == "__main__":
    generate()
