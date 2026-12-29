//! Read-only view of the NYXA agent mailbox: verified loading, derived status, wake signal.
//! Never writes to the mailbox store. The stored event chain stays the source of truth.
pub mod know;
pub mod out;
pub mod project;
pub mod store;
pub mod time;
pub mod watch;
pub mod work;
