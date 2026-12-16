//! Each build contains one binary transform with x86-64 size arguments.

use std::{mem::MaybeUninit, slice};

const WIDTH: usize = if cfg!(readings) { 2 } else { 4 };
const PLANES: usize = if cfg!(any(order, routes)) { 2 } else { 0 };
type Item = [u8; WIDTH];
type Target = MaybeUninit<Item>;
type Arena = MaybeUninit<u32>;

/// # Safety
/// Caller supplies live, disjoint, aligned buffers of the indicated lengths,
/// nonnull even at zero length. Only input must be initialized. The exclusive
/// output and scratch borrows last through this call and no references escape.
#[no_mangle]
pub unsafe extern "C" fn ax_batch(
    data: *const u8,
    len: usize,
    dest: *mut u8,
    cap: usize,
    scratch: *mut Arena,
    words: usize,
    written: *mut usize,
) -> u32 {
    if written.is_null() || !written.is_aligned() {
        return 2;
    }
    // SAFETY: the C owner reserves one usize for this result.
    unsafe { written.write(0) };
    if data.is_null()
        || dest.is_null()
        || scratch.is_null()
        || !scratch.is_aligned()
        || len > 1048576 * WIDTH
        || len % WIDTH != 0
    {
        return 2;
    }
    let count = len / WIDTH;
    let room = if cfg!(peak) { 1 } else { count };
    if cap < room * WIDTH || words < count * PLANES {
        return 18;
    }
    // SAFETY: sizes follow the capacity checks. Byte arrays have alignment 1.
    // Output and scratch storage may be unwritten, hence MaybeUninit.
    let src = unsafe { slice::from_raw_parts(data.cast::<Item>(), count) };
    let out = unsafe { slice::from_raw_parts_mut(dest.cast::<Target>(), room) };
    let temp = unsafe { slice::from_raw_parts_mut(scratch, count * PLANES) };
    match transform(src, out, temp) {
        Ok(n) if n <= room => {
            // SAFETY: outputs up to n were initialized by transform.
            unsafe { written.write(n * WIDTH) };
            0
        }
        Ok(_) => 18,
        Err(code) => code,
    }
}

#[cfg(transcode)]
fn transform(src: &[Item], out: &mut [Target], _: &mut [Arena]) -> Result<usize, u32> {
    for (&bytes, slot) in src.iter().zip(out) {
        slot.write(u32::from_be_bytes(bytes).to_le_bytes());
    }
    Ok(src.len())
}

#[cfg(peak)]
fn transform(src: &[Item], out: &mut [Target], _: &mut [Arena]) -> Result<usize, u32> {
    let high = src
        .iter()
        .copied()
        .map(u32::from_le_bytes)
        .max()
        .unwrap_or(0);
    out[0].write(high.to_le_bytes());
    Ok(1)
}

#[cfg(readings)]
fn transform(src: &[Item], out: &mut [Target], _: &mut [Arena]) -> Result<usize, u32> {
    let mut n = 0;
    for x in src
        .iter()
        .copied()
        .map(u16::from_be_bytes)
        .filter(|x| *x <= 50000)
    {
        out[n].write(((x + 5) / 10).to_le_bytes());
        n += 1;
    }
    Ok(n)
}

// Centralize the only conversion from uninitialized word storage. Every
// element is written before the borrow. No uninitialized data is ever read.
#[cfg(any(order, all(routes, matched)))]
fn initialize<F: FnMut(usize) -> u32>(slots: &mut [Arena], mut f: F) -> &mut [u32] {
    for (i, s) in slots.iter_mut().enumerate() {
        s.write(f(i));
    }
    // SAFETY: u32 and MaybeUninit<u32> have identical size and alignment.
    // All slots are initialized above and the slice retains the same lifetime.
    unsafe { slice::from_raw_parts_mut(slots.as_mut_ptr().cast::<u32>(), slots.len()) }
}

#[cfg(all(order, matched))]
fn few_words(items: &mut [u32]) -> bool {
    if items.len() < 256 {
        return false;
    }
    let mut index = [0u16; 512];
    let mut keys = [(0u32, 0u32); 128];
    let mut used = 0;
    for &word in items.iter() {
        let mut slot = (word.wrapping_mul(0x9e37_79b1) >> 23) as usize;
        let mut distance = 0;
        loop {
            let at = usize::from(index[slot]);
            if at == 0 {
                if used == keys.len() {
                    return false;
                }
                keys[used] = (word, 1);
                used += 1;
                index[slot] = used as u16;
                break;
            }
            let entry = &mut keys[at - 1];
            if entry.0 == word {
                entry.1 += 1;
                break;
            }
            distance += 1;
            if distance == 4 {
                return false;
            }
            slot = (slot + 1) & 511;
        }
    }
    let distinct = &mut keys[..used];
    distinct.sort_unstable_by_key(|pair| pair.0);
    let mut cursor = 0;
    for &(word, count) in distinct.iter() {
        let end = cursor + count as usize;
        items[cursor..end].fill(word);
        cursor = end;
    }
    assert_eq!(cursor, items.len());
    true
}

#[cfg(all(order, matched))]
fn radix(items: &mut [u32], temp: &mut [u32]) {
    if items.len() < 2 {
        return;
    }
    let mut hist = [[0u32; 256]; 4];
    for &x in items.iter() {
        for (row, digit) in hist.iter_mut().zip(x.to_le_bytes()) {
            row[usize::from(digit)] += 1;
        }
    }
    for row in &mut hist {
        let mut sum = 0;
        for val in row.iter_mut() {
            let count = *val;
            *val = sum;
            sum += count;
        }
        assert_eq!(sum as usize, items.len());
    }
    #[inline(always)]
    fn scatter<const K: usize>(from: &[u32], to: &mut [u32], row: &mut [u32; 256]) {
        for &x in from {
            let index = &mut row[usize::from(x.to_le_bytes()[K])];
            to[*index as usize] = x;
            *index += 1;
        }
    }
    scatter::<0>(items, temp, &mut hist[0]);
    scatter::<1>(temp, items, &mut hist[1]);
    scatter::<2>(items, temp, &mut hist[2]);
    scatter::<3>(temp, items, &mut hist[3]);
}

#[cfg(order)]
fn transform(src: &[Item], out: &mut [Target], arena: &mut [Arena]) -> Result<usize, u32> {
    let (a, _b) = arena.split_at_mut(src.len());
    let xs = initialize(a, |i| u32::from_le_bytes(src[i]));
    #[cfg(matched)]
    if !few_words(xs) {
        radix(xs, initialize(_b, |_| 0));
    }
    #[cfg(idiomatic)]
    xs.sort_unstable();
    for (&x, slot) in xs.iter().zip(out) {
        slot.write(x.to_le_bytes());
    }
    Ok(src.len())
}

#[cfg(routes)]
fn bucket(x: u32) -> u32 {
    x & 4095
}

#[cfg(all(routes, idiomatic))]
fn partition(stream: impl Iterator<Item = (u32, u32)>) -> Result<Vec<Vec<u32>>, u32> {
    let mut bins = Vec::new();
    bins.try_reserve_exact(4096).map_err(|_| 20u32)?;
    bins.resize_with(4096, Vec::new);
    for (x, k) in stream {
        let bin = bins.get_mut(k as usize).ok_or(19u32)?;
        if bin.len() == bin.capacity() {
            bin.try_reserve(1).map_err(|_| 20u32)?;
        }
        bin.push(x);
    }
    Ok(bins)
}

#[cfg(all(routes, matched))]
fn transform(src: &[Item], out: &mut [Target], arena: &mut [Arena]) -> Result<usize, u32> {
    if src.is_empty() {
        return Ok(0);
    }
    let (_, scratch) = arena.split_at_mut(src.len());
    let keys = initialize(scratch, |i| bucket(u32::from_le_bytes(src[i])));
    let mut next = Vec::<u32>::new();
    next.try_reserve_exact(4096).map_err(|_| 20u32)?;
    next.resize(4096, 0);
    for &key in keys.iter() {
        *next.get_mut(key as usize).ok_or(19u32)? += 1;
    }
    let mut position = 0;
    for count in &mut next {
        let entries = *count;
        *count = position;
        position += entries;
    }
    if position as usize != src.len() {
        return Err(2);
    }
    for key in keys.iter_mut() {
        let slot = &mut next[*key as usize];
        if *slot >= position {
            return Err(18);
        }
        *key = *slot;
        *slot += 1;
    }
    for (&word, &rank) in src.iter().zip(keys.iter()) {
        out.get_mut(rank as usize).ok_or(18u32)?.write(word);
    }
    Ok(src.len())
}

#[cfg(all(routes, idiomatic))]
fn transform(src: &[Item], out: &mut [Target], _: &mut [Arena]) -> Result<usize, u32> {
    let stream = src
        .iter()
        .copied()
        .map(u32::from_le_bytes)
        .map(|x| (x, bucket(x)));
    let bins = partition(stream)?;
    let mut n = 0;
    for v in bins {
        for x in v {
            out[n].write(x.to_le_bytes());
            n += 1;
        }
    }
    Ok(n)
}
