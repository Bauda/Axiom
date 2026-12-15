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
    for (k, row) in hist.iter_mut().enumerate() {
        let mut sum = 0;
        for val in row.iter_mut() {
            let count = *val;
            *val = sum;
            sum += count;
        }
        assert_eq!(sum as usize, items.len());
        let (from, to) = if k % 2 == 0 {
            (&items[..], &mut temp[..])
        } else {
            (&temp[..], &mut items[..])
        };
        for &x in from {
            let index = &mut row[usize::from(x.to_le_bytes()[k])];
            to[*index as usize] = x;
            *index += 1;
        }
    }
}

#[cfg(order)]
fn transform(src: &[Item], out: &mut [Target], arena: &mut [Arena]) -> Result<usize, u32> {
    let (a, _b) = arena.split_at_mut(src.len());
    let xs = initialize(a, |i| u32::from_le_bytes(src[i]));
    #[cfg(matched)]
    radix(xs, initialize(_b, |_| 0));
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

#[cfg(routes)]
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
    let (a, b) = arena.split_at_mut(src.len());
    let xs = initialize(a, |i| u32::from_le_bytes(src[i]));
    let keys = initialize(b, |i| bucket(xs[i]));
    let bins = partition(xs.iter().copied().zip(keys.iter().copied()))?;
    let mut n = 0;
    for v in &bins {
        xs[n..n + v.len()].copy_from_slice(v);
        n += v.len();
    }
    for (&x, slot) in xs.iter().zip(out) {
        slot.write(x.to_le_bytes());
    }
    Ok(n)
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
