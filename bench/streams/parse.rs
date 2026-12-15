//! Two Rust decoding strategies for identical wire semantics.

use crate::Event;

#[cfg(utf8)]
const NUMERIC: usize = 1;
#[cfg(utf8)]
const MAX_TEXT: usize = 4096;
#[cfg(totals)]
const MAX_TEXT: usize = 96;

#[cfg(totals)]
const NUMERIC: usize = 2;
#[cfg(kv)]
const NUMERIC: usize = 7;
#[cfg(alerts)]
const NUMERIC: usize = 9;

#[cfg(idiomatic)]
#[inline]
fn decimal(bytes: &mut &[u8], last: bool) -> Result<u32, u32> {
    let digits = if last {
        *bytes
    } else {
        let n = bytes.iter().position(|&b| b == b'\t').ok_or(10u32)?;
        let (digits, rest) = bytes.split_at(n);
        *bytes = &rest[1..];
        digits
    };
    if digits.is_empty()
        || digits.len() > 10
        || (digits.len() > 1 && digits[0] == b'0')
        || !digits.iter().all(u8::is_ascii_digit)
    {
        return Err(10);
    }
    std::str::from_utf8(digits)
        .map_err(|_| 10u32)?
        .parse()
        .map_err(|_| 12)
}

#[cfg(matched)]
#[inline]
fn decimal(bytes: &mut &[u8], last: bool) -> Result<u32, u32> {
    let mut value = 0u64;
    let mut n = 0;
    for &byte in *bytes {
        if byte == b'\t' {
            break;
        }
        let digit = byte.wrapping_sub(b'0');
        if digit > 9 || n >= 10 {
            return Err(10);
        }
        value = value * 10 + u64::from(digit);
        n += 1;
    }
    if n == 0 || (n > 1 && bytes[0] == b'0') || last != (n == bytes.len()) {
        return Err(10);
    }
    if !last {
        *bytes = &bytes[n + 1..];
    }
    u32::try_from(value).map_err(|_| 12)
}

#[cfg(all(any(totals, utf8), idiomatic))]
fn label(bytes: &[u8]) -> Result<(u32, u32), u32> {
    if bytes.iter().any(|b| matches!(b, b'\t' | b'\r' | b'\n' | 0)) {
        return Err(13);
    }
    let text = std::str::from_utf8(bytes).map_err(|_| 13u32)?;
    let hash = bytes.iter().fold(2166136261u32, |h, &c| {
        (h ^ u32::from(c)).wrapping_mul(16777619)
    });
    Ok((text.chars().count() as u32, hash))
}

#[cfg(all(any(totals, utf8), matched, by_scalar))]
fn label(mut bytes: &[u8]) -> Result<(u32, u32), u32> {
    #[inline]
    fn mix(hash: u32, byte: u8) -> u32 {
        (hash ^ u32::from(byte)).wrapping_mul(16777619)
    }
    let mut chars = 0;
    let mut hash = 2166136261u32;
    while let Some((&head, rest)) = bytes.split_first() {
        chars += 1;
        hash = mix(hash, head);
        bytes = match (head, rest) {
            (0 | b'\t' | b'\r' | b'\n', _) => return Err(13),
            (0..=0x7f, tail) => tail,
            (0xc2..=0xdf, [b @ 0x80..=0xbf, tail @ ..]) => {
                hash = mix(hash, *b);
                tail
            }
            (0xe0..=0xef, [b @ 0x80..=0xbf, c @ 0x80..=0xbf, tail @ ..]) => {
                if (head == 0xe0 && *b < 0xa0) || (head == 0xed && *b > 0x9f) {
                    return Err(13);
                }
                hash = mix(mix(hash, *b), *c);
                tail
            }
            (0xf0..=0xf4, [b @ 0x80..=0xbf, c @ 0x80..=0xbf, d @ 0x80..=0xbf, tail @ ..]) => {
                if (head == 0xf0 && *b < 0x90) || (head == 0xf4 && *b > 0x8f) {
                    return Err(13);
                }
                hash = mix(mix(mix(hash, *b), *c), *d);
                tail
            }
            _ => return Err(13),
        };
    }
    Ok((chars, hash))
}

#[cfg(all(any(totals, utf8), matched, not(by_scalar)))]
fn label(bytes: &[u8]) -> Result<(u32, u32), u32> {
    let mut todo = 0;
    let mut low = 0x80;
    let mut high = 0xbf;
    let mut chars = 0;
    let mut hash = 2166136261u32;
    for &c in bytes {
        hash = (hash ^ u32::from(c)).wrapping_mul(16777619);
        if todo != 0 {
            if c < low || c > high {
                return Err(13);
            }
            low = 0x80;
            high = 0xbf;
            todo -= 1;
        } else {
            chars += 1;
            todo = match c {
                b'\t' | b'\r' | b'\n' | 0 => return Err(13),
                0..=0x7f => 0,
                0xc2..=0xdf => 1,
                0xe0..=0xef => {
                    if c == 0xe0 {
                        low = 0xa0
                    }
                    if c == 0xed {
                        high = 0x9f
                    }
                    2
                }
                0xf0..=0xf4 => {
                    if c == 0xf0 {
                        low = 0x90
                    }
                    if c == 0xf4 {
                        high = 0x8f
                    }
                    3
                }
                _ => return Err(13),
            };
        }
    }
    if todo == 0 {
        Ok((chars, hash))
    } else {
        Err(13)
    }
}

pub fn event(mut bytes: &[u8]) -> Result<Event, u32> {
    if decimal(&mut bytes, false)? != 1 {
        return Err(11);
    }
    let mut values = Event::default();
    for (i, dest) in values[..NUMERIC].iter_mut().enumerate() {
        *dest = decimal(&mut bytes, !cfg!(any(totals, utf8)) && i + 1 == NUMERIC)?;
    }
    #[cfg(any(totals, utf8))]
    {
        if bytes.len() > MAX_TEXT {
            return Err(13);
        }
        let (count, hash) = label(bytes)?;
        values[NUMERIC] = bytes.len() as u32;
        values[NUMERIC + 1] = count;
        values[NUMERIC + 2] = hash;
    }
    Ok(values)
}
