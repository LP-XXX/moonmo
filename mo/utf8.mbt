///|
fn decode_string(
  bytes : BytesView,
  table : String,
  index : Int32,
  charset : String?,
) -> String raise MoError {
  if charset is None {
    for byte in bytes {
      if byte >= 0x80 {
        raise UnsupportedCharset(
          declared="unspecified (non-ASCII bytes present)",
        )
      }
    }
  }
  @utf8.decode(bytes) catch {
    _ => raise InvalidUtf8(table~, index~, byte_offset=malformed_offset(bytes))
  }
}

///|
/// Only called after strict decoding fails. Count complete RFC 3629 sequences
/// from the start of this descriptor, including any BOM and embedded NULs.
fn malformed_offset(bytes : BytesView) -> Int32 {
  let mut i = 0
  while i < bytes.length() {
    let lead = bytes[i]
    let width = match lead {
      0..<=0x7f => 1
      0xc2..<=0xdf => 2
      0xe0..<=0xef => 3
      0xf0..<=0xf4 => 4
      _ => return i
    }
    if bytes.length() - i < width {
      return i
    }
    for j in 1..<width {
      let b = bytes[i + j]
      if b < 0x80 || b > 0xbf {
        return i
      }
    }
    // Exclude overlong forms, UTF-16 surrogates and values above U+10FFFF.
    if (lead == 0xe0 && bytes[i + 1] < 0xa0) ||
      (lead == 0xed && bytes[i + 1] >= 0xa0) ||
      (lead == 0xf0 && bytes[i + 1] < 0x90) ||
      (lead == 0xf4 && bytes[i + 1] >= 0x90) {
      return i
    }
    i += width
  }
  i
}
