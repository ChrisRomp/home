"""Check that the ARM MPY entry trampoline actually reaches mpy_init."""

import argparse
import importlib.util
from pathlib import Path
import struct
import sys

def thumb_entry(code):
    first, second = struct.unpack_from("<HH", code)
    if first & 0xF800 == 0xE000:
        offset = (first & 0x7FF) << 1
        if offset & 0x800:
            offset -= 0x1000
        return 4 + offset
    if first & 0xF800 == 0xF000 and second & 0xD000 == 0x9000:
        sign = (first >> 10) & 1
        i1 = 1 ^ ((second >> 13) & 1) ^ sign
        i2 = 1 ^ ((second >> 11) & 1) ^ sign
        offset = ((sign << 24) | (i1 << 23) | (i2 << 22)
                  | ((first & 0x3FF) << 12) | ((second & 0x7FF) << 1))
        if sign:
            offset -= 1 << 25
        return 4 + offset
    return 0


def check(mpy_dir, object_path, module_path):
    from elftools.elf.elffile import ELFFile

    sys.path.insert(0, str(mpy_dir / "py"))
    tool_path = mpy_dir / "tools/mpy-tool.py"
    spec = importlib.util.spec_from_file_location("nes_mpy_tool", tool_path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    tool.config.native_arch = tool.MP_NATIVE_ARCH_NONE
    tool.global_qstrs = tool.GlobalQStrList()
    module = tool.read_mpy(str(module_path))
    code = module.raw_code.fun_data
    target = thumb_entry(code)
    with object_path.open("rb") as file:
        elf = ELFFile(file)
        symbol = elf.get_section_by_name(".symtab").get_symbol_by_name("mpy_init")[0]
        section = elf.get_section(symbol["st_shndx"]).data()
        offset = symbol["st_value"] & ~1
        expected = section[offset:offset + 12]
    if len(expected) != 12 or target < 0 or code[target:target + 12] != expected:
        raise ValueError(
            "Native entry does not reach mpy_init; link bindings.o before the C++ objects"
        )
    print("Native entry verified at byte", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mpy-dir", type=Path, required=True)
    parser.add_argument("--object", type=Path, required=True)
    parser.add_argument("--module", type=Path, required=True)
    args = parser.parse_args()
    try:
        check(args.mpy_dir, args.object, args.module)
    except (OSError, ValueError) as exc:
        print("Native verification failed:", exc, file=sys.stderr)
        sys.exit(1)
