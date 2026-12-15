//! Independent, safe processing of one event from an exclusively owned stream.
//! Build one kernel per program. The only raw operations are in the FFI adapters.

#![deny(unsafe_op_in_unsafe_fn)]

mod parse;

#[cfg(utf8)]
type Store = [u32; 1];
#[cfg(utf8)]
type Event = [u32; 4];
#[cfg(utf8)]
type Reply = [u32; 4];

#[cfg(utf8)]
fn step(_: &mut Store, [tag, bytes, chars, hash]: Event) -> Result<Reply, u32> {
    if bytes > 4096 || chars > bytes || bytes > chars * 4 || (bytes == 0 && hash != 2166136261) {
        return Err(13);
    }
    Ok([bytes, chars, hash, tag])
}

#[cfg(totals)]
type Store = [u32; 4096 * 4];
#[cfg(totals)]
type Event = [u32; 5];
#[cfg(totals)]
type Reply = [u32; 5];

#[cfg(kv)]
type Store = [u32; 4096 * 8];
#[cfg(kv)]
type Event = [u32; 7];
#[cfg(kv)]
type Reply = [u32; 3];

#[cfg(alerts)]
type Store = [u32; 256 * 3 + 32768 * 5];
#[cfg(alerts)]
type Event = [u32; 9];
#[cfg(alerts)]
type Reply = [u32; 4];

#[cfg(totals)]
fn step(state: &mut Store, [key, amount, bytes, chars, hash]: Event) -> Result<Reply, u32> {
    if bytes > 96 || chars > bytes || bytes > chars * 4 || (bytes == 0 && hash != 2166136261) {
        return Err(13);
    }
    if chars == 0 {
        return Err(14);
    }
    let row = state
        .as_chunks_mut::<4>()
        .0
        .get_mut(key as usize)
        .ok_or(15u32)?;
    let [total, count, peak, _] = *row;
    if let (Some(sum), Some(n)) = (total.checked_add(amount), count.checked_add(1)) {
        let max = peak.max(amount);
        *row = [sum, n, max, hash];
        Ok([0, sum, n, max, chars])
    } else {
        Ok([1, total, count, peak, chars])
    }
}

#[cfg(kv)]
fn step(state: &mut Store, [op, key, seq, value, expect, now, until]: Event) -> Result<Reply, u32> {
    let valid = match op {
        0 => seq | value | expect | until == 0,
        1 => seq != 0 && expect == 0,
        2 => seq != 0 && (value | expect | until) == 0,
        3 => seq != 0,
        _ => false,
    };
    if !valid {
        return Err(14);
    }
    let row = state
        .as_chunks_mut::<8>()
        .0
        .get_mut(key as usize)
        .ok_or(15u32)?;
    let [rev, live, data, deadline, clock, last_seq, last_op, checked_rev] = *row;
    if now < clock {
        return Ok([6, rev, 0]);
    }
    row[4] = now;
    let present = live != 0 && (deadline == 0 || now < deadline);
    if op == 0 {
        return Ok([u32::from(!present), rev, if present { data } else { 0 }]);
    }
    let code = if seq <= last_seq {
        let retry = seq == last_seq
            && op == last_op
            && value == data
            && expect == checked_rev
            && until == deadline;
        if retry {
            0
        } else {
            3
        }
    } else if until != 0 && until <= now {
        5
    } else if op != 1 && !present {
        1
    } else if op == 3 && expect != rev {
        2
    } else {
        // Every successful mutation has a strictly increasing positive sequence.
        let next = rev + 1;
        *row = [next, u32::from(op != 2), value, until, now, seq, op, expect];
        return Ok([0, next, 0]);
    };
    Ok([code, rev, 0])
}

#[cfg(alerts)]
fn step(
    state: &mut Store,
    [op, account, topic, province, selection, generation, attempt, now, until]: Event,
) -> Result<Reply, u32> {
    if op > 6
        || account >= 256
        || topic >= 128
        || province >= 32
        || generation == 0
        || (op <= 1 && (selection == 0) != (op == 1))
    {
        return Err(14);
    }
    let (accounts, jobs) = state.split_at_mut(256 * 3);
    let account = account as usize;
    let sub = &mut accounts.as_chunks_mut::<3>().0[account];
    let [epoch, mask, clock] = *sub;
    if now < clock {
        return Ok([7, epoch, 0, 0]);
    }
    sub[2] = now;
    if op <= 1 {
        if generation > epoch || (generation == epoch && selection == mask) {
            *sub = [generation, selection, now];
            return Ok([0, generation, 0, 0]);
        }
        return Ok([1, epoch, 0, 0]);
    }
    if generation != epoch || mask == 0 {
        return Ok([1, epoch, 0, 0]);
    }
    let job = &mut jobs.as_chunks_mut::<5>().0[account * 128 + topic as usize];
    let [ticket, phase, expiry, tries, ready] = *job;
    if ticket != epoch {
        if op == 2 && (mask >> province) & 1 == 1 && until > now {
            *job = [epoch, 1, until, 0, now];
            return Ok([0, epoch, 1, 0]);
        }
        return Ok([if op == 6 { 0 } else { 3 }, epoch, 0, 0]);
    }

    let stage = if phase != 3 && now >= expiry {
        4
    } else {
        phase
    };
    let code = if op == 6 {
        0
    } else if op == 2 {
        2
    } else if stage == 0 || stage >= 3 {
        3
    } else if op != 4 && tries >= 6 {
        6
    } else if op != 4 && (until <= now || until >= expiry) {
        4
    } else if op == 3 && now >= ready {
        job[1] = 2;
        job[3] = tries + 1;
        job[4] = until;
        return Ok([0, epoch, 2, tries + 1]);
    } else if op != 3 && stage == 2 && now < ready && attempt == tries {
        if op == 4 {
            job[1] = 3;
        } else {
            job[1] = 1;
            job[4] = until;
        }
        return Ok([0, epoch, job[1], tries]);
    } else {
        5
    };
    Ok([code, epoch, stage, tries])
}

/// # Safety
/// Caller owns a zero-initialized store across calls. Arguments never overlap.
/// Input is initialized and valid for one Event. Output holds one aligned Reply
/// and need not be initialized. None of the borrowed storage escapes.
#[no_mangle]
pub unsafe extern "C" fn ax_step(state: &mut Store, event: &Event, out: *mut Reply) -> u32 {
    match step(state, *event) {
        Ok(reply) => {
            // SAFETY: the C caller reserves exactly Reply storage.
            unsafe { out.write(reply) };
            0
        }
        Err(code) => code,
    }
}

/// # Safety
/// Same ownership and output requirements as ax_step. Data must be nonnull and
/// point to len initialized bytes in one live allocation, even on empty input.
#[no_mangle]
pub unsafe extern "C" fn ax_frame(
    state: &mut Store,
    data: *const u8,
    len: u32,
    out: *mut Reply,
) -> u32 {
    if len == 0 || len > 4096 {
        return 10;
    }
    // SAFETY: caller provides a bounded, disjoint slice valid throughout this call.
    let bytes = unsafe { std::slice::from_raw_parts(data, len as usize) };
    match parse::event(bytes).and_then(|input| step(state, input)) {
        Ok(reply) => {
            // SAFETY: the caller provides aligned, exclusive storage.
            unsafe { out.write(reply) };
            0
        }
        Err(code) => code,
    }
}
