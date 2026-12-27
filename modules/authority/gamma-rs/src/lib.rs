//! NYXA gamma gate. `gate` holds the decision, `target` the protected-surface check, `time` the timestamps, `ffi` the byte interface.
//! No dependencies, no I/O, no clock, no global state: the same input always gives the same decision.
pub mod ffi;
pub mod gate;
pub mod target;
pub mod time;
