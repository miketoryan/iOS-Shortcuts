"""Inspect trusted small Shortcuts exports. Does not authenticate signatures."""
import plistlib
import struct
import lzfse


def require(test, message):
    if not test:
        raise ValueError(message)


def unpack(data):
    """Read the single Shortcut.wflow layout observed in iOS and HubSign samples."""
    require(data[:4] == b'AEA1' and 100 < len(data) <= 2**20, 'Expected small AEA1')
    profile, size = struct.unpack_from('<II', data, 4)
    require(profile == 0 and 0 < size < len(data)-12, 'Unsupported AEA layout')
    chain = plistlib.loads(data[12:12+size]).get('SigningCertificateChain')
    require(isinstance(chain, list) and len(chain) >= 2 and
            all(isinstance(c, bytes) and c for c in chain), 'No certificate chain')
    # Only support the observed single block. Fail closed on format changes.
    offset = max(data.rfind(tag, 12+size) for tag in (b'bvxn', b'bvx2', b'bvx-'))
    require(offset > 0 and data.endswith(b'bvx$'), 'Unsupported payload')
    expected = int.from_bytes(data[offset+4:offset+8], 'little')
    require(0 < expected <= 2**20, 'Unexpected expanded size')
    aa = lzfse.decompress(data[offset:])
    require(len(aa) == expected, 'Bad block length')
    pos = 0
    for typ, path in [(b'D', b''), (b'F', b'Shortcut.wflow')]:
        length = int.from_bytes(aa[pos+4:pos+6], 'little')
        header = aa[pos:pos+length]
        prefix = b'TYP1'+typ+b'PATP'+struct.pack('<H', len(path))+path
        require(header[:4] == b'AA01' and header[6:].startswith(prefix), 'Bad archive member')
        pos += length
    require(header[-6:-2] == b'DATA' and
            int.from_bytes(header[-2:], 'little') == len(aa)-pos, 'Bad workflow size')
    require(aa[pos:].startswith(b'bplist00'), 'Expected binary plist')
    return aa[pos:]


def decode(data):
    return plistlib.loads(unpack(data) if data.startswith(b'AEA1') else data)


def canonical(obj):
    return plistlib.dumps(obj, fmt=plistlib.FMT_XML, sort_keys=True)


def compare(before, signed):
    after = plistlib.loads(unpack(signed))
    key = 'WFWorkflowClientVersion'
    require(isinstance(after.get(key), str) and after[key], 'Missing client version')
    require(canonical(before) == canonical({**after, key: before[key]}),
            'Signing changed workflow beyond client version')
    return before[key], after[key]
