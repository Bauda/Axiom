#![no_std]
// Standalone object. The caller supplies aligned, disjoint slots at the common ABI.
#[no_mangle]
pub extern "C" fn ax_eval(input: &[i64; 2], out: &mut i64) -> i32 {
    let (Ok(x), Ok(y)) = (u32::try_from(input[0]), u32::try_from(input[1])) else {
        return 2;
    };
    #[cfg(midpoint)]
    if x > y {
        return 3;
    }

    #[cfg(all(midpoint, matched))]
    let Some(value) = x.checked_add((y - x) / 2) else {
        return 4;
    };
    #[cfg(all(midpoint, idiom))]
    let value = x.midpoint(y);

    #[cfg(all(retry, matched))]
    let value = if x > y / 3 { y } else {
        let Some(v) = x.checked_mul(3) else { return 4; };
        v
    };
    #[cfg(all(retry, idiom))]
    let value = x.saturating_mul(3).min(y);

    #[cfg(all(distance, matched))]
    let value = if x >= y { x-y } else { y-x };
    #[cfg(all(distance, idiom))]
    let value = x.abs_diff(y);

    #[cfg(all(cyclic, matched))]
    let value = ((x % 24) + (y % 24)) % 24;
    #[cfg(all(cyclic, idiom))]
    let value = ((u64::from(x)+u64::from(y)) % 24) as u32;

    #[cfg(all(window, matched))]
    let value = if x < y { 0 } else if x-y <= 60 { 1 } else if x-y < 3600 { 2 } else { 3 };
    #[cfg(all(window, idiom))]
    let value = match x.checked_sub(y) {
        None => 0u32,
        Some(0..=60) => 1,
        Some(61..=3599) => 2,
        _ => 3,
    };
    *out = i64::from(value);
    0
}
