"""Black Cactus BCP archives ("PAK File 2.01"), as used by Warrior Kings: Battles 1.23.

Layout: a 0x30-byte text header, then u32 table_offset, u32 table_size at 0x30. The table holds u32 count, then
count entries of five u32 (start, end, unpacked size, checksum, form), then the directory tree: u32 file count,
files (u32 entry index, u64 FILETIME, u8 name length, UTF-16LE name), u32 folder count, folders (u8 length, name,
then the same structure again). Form 1 = stored, 4 = LZRW3, 2 = empty placeholder. The game ignores the checksum
(AdrienTD's bcppack writes 0 and its archives load).

Usage:
  python tools/bcp.py list <archive.bcp> [filter]
  python tools/bcp.py extract <archive.bcp> <out_dir> [filter]
  python tools/bcp.py pack <in_dir> <archive.bcp>
"""
import os
import struct
import sys
import time

HEADER = b"PAK File 2.01 (c) Black Cactus Games Limited \xff\x12\x00"
FORM_STORED, FORM_EMPTY, FORM_LZRW3 = 1, 2, 4


class Entry:
    __slots__ = ("path", "start", "end", "size", "checksum", "form", "filetime")

    def __init__(self, path, start, end, size, checksum, form, filetime):
        self.path, self.start, self.end, self.size = path, start, end, size
        self.checksum, self.form, self.filetime = checksum, form, filetime


def read_index(path):
    """Return the archive's entries in directory order (paths use '/')."""
    with open(path, "rb") as f:
        head = f.read(0x38)
        if not head.startswith(b"PAK File 2.01"):
            raise ValueError(f"{path}: not a 2.01 BCP ({head[:13]!r})")
        off, size = struct.unpack_from("<II", head, 0x30)
        f.seek(off)
        t = f.read(size)
    count = struct.unpack_from("<I", t, 0)[0]
    raw = [struct.unpack_from("<5I", t, 4 + i * 20) for i in range(count)]
    pos = 4 + count * 20
    out = []

    def name():
        nonlocal pos
        n = t[pos]
        s = t[pos + 1:pos + 1 + 2 * n].decode("utf-16le")
        pos += 1 + 2 * n
        return s

    def walk(prefix):
        nonlocal pos
        nfiles = struct.unpack_from("<I", t, pos)[0]
        pos += 4
        for _ in range(nfiles):
            idx, ft = struct.unpack_from("<IQ", t, pos)
            pos += 12
            out.append(Entry(prefix + name(), *raw[idx], ft))
        ndirs = struct.unpack_from("<I", t, pos)[0]
        pos += 4
        for _ in range(ndirs):
            walk(prefix + name() + "/")

    walk("")
    return out


def lzrw3_decompress(src, size):
    """Ross Williams' LZRW3: 4-byte flag (1 = stored), 16-bit control words, 12-bit hash-table copy items."""
    if src[:4] == b"\x01\x00\x00\x00":
        return bytes(src[4:4 + size])
    dst = bytearray(b"123456789012345678")  # the hash table starts pointing at this string
    base = len(dst)
    table = [0] * 4096

    def h(q):
        return ((40543 * ((dst[q] << 8) ^ (dst[q + 1] << 4) ^ dst[q + 2])) >> 4) & 0xFFF

    i, n, control, literals = 4, len(src), 1, 0
    while i < n and len(dst) - base < size:
        if control == 1:
            control = 0x10000 | src[i] | (src[i + 1] << 8)
            i += 2
        if control & 1:
            lenmt = src[i]
            idx = ((lenmt & 0xF0) << 4) | src[i + 1]
            i += 2
            p, ziv = table[idx], len(dst)
            for k in range((lenmt & 0xF) + 3):
                dst.append(dst[p + k])
            if literals:
                r = ziv - literals
                table[h(r)] = r
                if literals == 2:
                    table[h(r + 1)] = r + 1
                literals = 0
            table[idx] = ziv
        else:
            dst.append(src[i])
            i += 1
            literals += 1
            if literals == 3:
                q = len(dst) - 3
                table[h(q)] = q
                literals = 2
        control >>= 1
    return bytes(dst[base:base + size])


def read_file(path, entry):
    if entry.form == FORM_EMPTY:
        return b""
    with open(path, "rb") as f:
        f.seek(entry.start)
        data = f.read(entry.end - entry.start)
    if entry.form == FORM_STORED:
        return data
    if entry.form == FORM_LZRW3:
        return lzrw3_decompress(data, entry.size)
    raise ValueError(f"{entry.path}: unknown form {entry.form}")


def read_by_name(path, name):
    """One file by case-insensitive path, or None."""
    want = name.replace("\\", "/").lower()
    for e in read_index(path):
        if e.path.lower() == want:
            return read_file(path, e)
    return None


def pack(files, out_path):
    """Write a stored (uncompressed) BCP. files: {archive path with '/': bytes}."""
    tree = {}
    for p in sorted(files, key=str.lower):
        node = tree
        parts = p.split("/")
        for d in parts[:-1]:
            node = node.setdefault(d + "/", {})
        node[parts[-1]] = p
    ft = int((time.time() + 11644473600) * 10_000_000)
    entries, blob, order = [], bytearray(), []
    start = 0x38

    def add(p):
        nonlocal start
        data = files[p]
        entries.append((start, start + len(data), len(data), 0, FORM_STORED))
        blob.extend(data)
        start += len(data)
        return len(entries) - 1

    def name(s):
        b = s.encode("utf-16le")
        if len(s) > 255:
            raise ValueError(f"name too long: {s}")
        return bytes([len(s)]) + b

    def walk(node):
        out = bytearray()
        names = [k for k in node if not k.endswith("/")]
        dirs = [k for k in node if k.endswith("/")]
        out += struct.pack("<I", len(names))
        for k in names:
            out += struct.pack("<IQ", add(node[k]), ft) + name(k)
        out += struct.pack("<I", len(dirs))
        for k in dirs:
            out += name(k[:-1]) + walk(node[k])
        return out

    tree_bytes = walk(tree)
    table = struct.pack("<I", len(entries)) + b"".join(struct.pack("<5I", *e) for e in entries) + tree_bytes
    with open(out_path, "wb") as f:
        f.write(HEADER + struct.pack("<II", 0x38 + len(blob), len(table)) + blob + table)


def pack_dir(in_dir, out_path):
    files = {}
    for root, _, names in os.walk(in_dir):
        for n in names:
            full = os.path.join(root, n)
            with open(full, "rb") as f:
                files[os.path.relpath(full, in_dir).replace(os.sep, "/")] = f.read()
    pack(files, out_path)
    return len(files)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 64
    cmd = argv[1]
    if cmd == "list":
        flt = argv[3].lower() if len(argv) > 3 else ""
        for e in read_index(argv[2]):
            if flt in e.path.lower():
                print(f"{e.size:10d} f{e.form} {e.path}")
    elif cmd == "extract":
        flt = argv[4].lower() if len(argv) > 4 else ""
        n = 0
        for e in read_index(argv[2]):
            if flt in e.path.lower():
                dest = os.path.join(argv[3], *e.path.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(read_file(argv[2], e))
                n += 1
        print(f"{n} files extracted")
    elif cmd == "pack":
        print(f"{pack_dir(argv[2], argv[3])} files packed")
    else:
        print(__doc__)
        return 64
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
